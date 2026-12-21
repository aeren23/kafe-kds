"""Products, recipes, and costing router (G2, G3, G5)."""

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy.orm import Session

from kds.api.deps import get_db
from kds.api.rounding import r_money, r_qty, r_rate, r_unit_price
from kds.api.schemas.products import (
    ProductCostListOut,
    ProductCostOut,
    ProductCreate,
    ProductOut,
    ProductUpdate,
    RecipeDetailOut,
    RecipeLineOut,
    RecipePreviewIn,
    RecipeReplaceIn,
)
from kds.db.models import Product
from kds.services import costing as cost_svc
from kds.services import products as prod_svc

router = APIRouter(prefix="/products", tags=["products"])


def _prod_to_out(p: Product) -> ProductOut:
    return ProductOut(
        id=p.id,
        code=p.code,
        name=p.name,
        menu_price=r_money(float(p.menu_price)),
        planned_daily_sales=r_qty(float(p.planned_daily_sales)),
        active=p.active,
    )


def _line_to_out(ln: cost_svc.RecipeLineCost) -> RecipeLineOut:
    return RecipeLineOut(
        ingredient_id=ln.ingredient_id,
        ingredient_code=ln.ingredient_code,
        ingredient_name=ln.ingredient_name,
        unit=ln.unit,
        net_quantity=r_qty(ln.net_quantity),
        waste_rate=r_rate(ln.waste_rate),
        gross_quantity=r_qty(ln.gross_quantity),
        unit_price=r_unit_price(ln.unit_price),
        line_cost=r_money(ln.line_cost),
    )


def _detail_to_out(detail: prod_svc.RecipeDetail) -> RecipeDetailOut:
    return RecipeDetailOut(
        product_id=detail.product_id,
        product_code=detail.product_code,
        product_name=detail.product_name,
        menu_price=r_money(detail.menu_price),
        net_price=r_money(detail.net_price),
        cost=r_money(detail.cost),
        margin=r_rate(detail.margin),
        below_threshold=detail.below_threshold,
        lines=[_line_to_out(ln) for ln in detail.lines],
    )


@router.get("", response_model=list[ProductOut])
def list_products(
    active_only: bool = False, db: Session = Depends(get_db)
) -> list[ProductOut]:
    """List menu products ordered by code."""
    return [_prod_to_out(p) for p in prod_svc.list_products(db, active_only=active_only)]


@router.post("", response_model=ProductOut, status_code=201)
def create_product(payload: ProductCreate, db: Session = Depends(get_db)) -> ProductOut:
    """Create a menu product."""
    return _prod_to_out(prod_svc.create_product(db, **payload.model_dump()))


@router.get("/costs", response_model=ProductCostListOut)
def list_product_costs(
    threshold: float | None = Query(default=None, ge=0, lt=1),
    db: Session = Depends(get_db),
) -> ProductCostListOut:
    """Return live portion costs, net prices, margins, and threshold alerts."""
    eff_threshold, items = cost_svc.list_product_costs(db, threshold=threshold)
    return ProductCostListOut(
        threshold=r_rate(eff_threshold),
        items=[
            ProductCostOut(
                id=s.id,
                code=s.code,
                name=s.name,
                menu_price=r_money(s.menu_price),
                net_price=r_money(s.net_price),
                cost=r_money(s.cost),
                margin=r_rate(s.margin),
                below_threshold=s.below_threshold,
                has_recipe=s.has_recipe,
                active=s.active,
            )
            for s in items
        ],
    )


@router.post("/recipe-preview", response_model=RecipeDetailOut)
def preview_recipe(
    payload: RecipePreviewIn, db: Session = Depends(get_db)
) -> RecipeDetailOut:
    """Calculate recipe gross quantities, cost, and margin without saving."""
    lines, summary = prod_svc.preview_recipe(
        db,
        menu_price=payload.menu_price,
        items=[(i.ingredient_id, i.net_quantity) for i in payload.items],
    )
    return RecipeDetailOut(
        product_id=summary.id,
        product_code=summary.code,
        product_name=summary.name,
        menu_price=r_money(summary.menu_price),
        net_price=r_money(summary.net_price),
        cost=r_money(summary.cost),
        margin=r_rate(summary.margin),
        below_threshold=summary.below_threshold,
        lines=[_line_to_out(ln) for ln in lines],
    )


@router.get("/{product_id}", response_model=ProductOut)
def get_product(product_id: int, db: Session = Depends(get_db)) -> ProductOut:
    """Get product details by ID."""
    return _prod_to_out(prod_svc.get_product(db, product_id))


@router.put("/{product_id}", response_model=ProductOut)
def update_product(
    product_id: int, payload: ProductUpdate, db: Session = Depends(get_db)
) -> ProductOut:
    """Update product fields."""
    return _prod_to_out(
        prod_svc.update_product(db, product_id, payload.model_dump(exclude_unset=True))
    )


@router.delete("/{product_id}", status_code=204)
def delete_product(product_id: int, db: Session = Depends(get_db)) -> Response:
    """Delete a product if it has no sales history (cascades recipe items)."""
    prod_svc.delete_product(db, product_id)
    return Response(status_code=204)


@router.get("/{product_id}/recipe", response_model=RecipeDetailOut)
def get_recipe(product_id: int, db: Session = Depends(get_db)) -> RecipeDetailOut:
    """Read recipe lines and live cost/margin for a product."""
    return _detail_to_out(prod_svc.get_recipe(db, product_id))


@router.put("/{product_id}/recipe", response_model=RecipeDetailOut)
def replace_recipe(
    product_id: int, payload: RecipeReplaceIn, db: Session = Depends(get_db)
) -> RecipeDetailOut:
    """Replace all recipe lines for a product and return updated cost/margin."""
    detail = prod_svc.replace_recipe(
        db,
        product_id,
        [(i.ingredient_id, i.net_quantity) for i in payload.items],
    )
    return _detail_to_out(detail)
