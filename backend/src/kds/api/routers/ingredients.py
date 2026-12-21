"""Ingredients router (G1, G4)."""

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy.orm import Session

from kds.api.deps import get_db
from kds.api.rounding import r_money, r_qty, r_rate, r_unit_price
from kds.api.schemas.ingredients import (
    AffectedProductOut,
    IngredientCreate,
    IngredientOut,
    IngredientUpdate,
    IngredientUpdateOut,
    PriceHistoryItemOut,
    PriceHistoryOut,
)
from kds.db.models import Ingredient
from kds.services import ingredients as ing_svc

router = APIRouter(prefix="/ingredients", tags=["ingredients"])


def _ing_to_out(ing: Ingredient) -> IngredientOut:
    return IngredientOut(
        id=ing.id,
        code=ing.code,
        name=ing.name,
        unit=ing.unit.value,
        package_size=r_qty(float(ing.package_size)),
        package_price=r_money(float(ing.package_price)),
        unit_price=r_unit_price(ing.unit_price),
        waste_rate=r_rate(float(ing.waste_rate)),
        lead_time_days=ing.lead_time_days,
        order_cost=r_money(float(ing.order_cost)),
        shelf_life_days=ing.shelf_life_days,
        active=ing.active,
        created_at=ing.created_at,
    )


@router.get("", response_model=list[IngredientOut])
def list_ingredients(
    active_only: bool = False, db: Session = Depends(get_db)
) -> list[IngredientOut]:
    """List all ingredients ordered by code."""
    return [_ing_to_out(i) for i in ing_svc.list_ingredients(db, active_only=active_only)]


@router.post("", response_model=IngredientOut, status_code=201)
def create_ingredient(payload: IngredientCreate, db: Session = Depends(get_db)) -> IngredientOut:
    """Create a new ingredient."""
    ing = ing_svc.create_ingredient(db, **payload.model_dump())
    return _ing_to_out(ing)


@router.get("/price-history", response_model=list[PriceHistoryItemOut])
def list_all_price_history(
    limit: int = Query(default=100, ge=1, le=1000),
    db: Session = Depends(get_db),
) -> list[PriceHistoryItemOut]:
    """Return recent price changes across all ingredients."""
    rows = ing_svc.list_all_price_history(db, limit=limit)
    return [
        PriceHistoryItemOut(
            id=r.id,
            ingredient_id=r.ingredient_id,
            ingredient_code=r.ingredient.code,
            ingredient_name=r.ingredient.name,
            old_unit_price=r_unit_price(float(r.old_unit_price)),
            new_unit_price=r_unit_price(float(r.new_unit_price)),
            old_package_price=r_money(float(r.old_package_price)),
            new_package_price=r_money(float(r.new_package_price)),
            old_package_size=r_qty(float(r.old_package_size)),
            new_package_size=r_qty(float(r.new_package_size)),
            changed_at=r.changed_at,
        )
        for r in rows
    ]


@router.get("/{ingredient_id}", response_model=IngredientOut)
def get_ingredient(ingredient_id: int, db: Session = Depends(get_db)) -> IngredientOut:
    """Get a single ingredient by ID."""
    return _ing_to_out(ing_svc.get_ingredient(db, ingredient_id))


@router.delete("/{ingredient_id}", status_code=204)
def delete_ingredient(ingredient_id: int, db: Session = Depends(get_db)) -> Response:
    """Delete an unreferenced ingredient; returns 409 if used in recipes/stock/orders."""
    ing_svc.delete_ingredient(db, ingredient_id)
    return Response(status_code=204)


@router.put("/{ingredient_id}", response_model=IngredientUpdateOut)
def update_ingredient(
    ingredient_id: int, payload: IngredientUpdate, db: Session = Depends(get_db)
) -> IngredientUpdateOut:
    """Update ingredient; logs price history and returns affected products on price change."""
    ing, impacts = ing_svc.update_ingredient(
        db, ingredient_id, payload.model_dump(exclude_unset=True)
    )
    base = _ing_to_out(ing)
    return IngredientUpdateOut(
        **base.model_dump(),
        affected_products=[
            AffectedProductOut(
                product_id=imp.product_id,
                code=imp.code,
                name=imp.name,
                old_cost=r_money(imp.old_cost),
                new_cost=r_money(imp.new_cost),
                old_margin=r_rate(imp.old_margin),
                new_margin=r_rate(imp.new_margin),
                below_threshold=imp.below_threshold,
            )
            for imp in impacts
        ],
    )


@router.get("/{ingredient_id}/price-history", response_model=list[PriceHistoryOut])
def get_price_history(
    ingredient_id: int, db: Session = Depends(get_db)
) -> list[PriceHistoryOut]:
    """Return price change history for an ingredient."""
    rows = ing_svc.get_price_history(db, ingredient_id)
    return [
        PriceHistoryOut(
            id=r.id,
            ingredient_id=r.ingredient_id,
            old_unit_price=r_unit_price(float(r.old_unit_price)),
            new_unit_price=r_unit_price(float(r.new_unit_price)),
            old_package_price=r_money(float(r.old_package_price)),
            new_package_price=r_money(float(r.new_package_price)),
            old_package_size=r_qty(float(r.old_package_size)),
            new_package_size=r_qty(float(r.new_package_size)),
            changed_at=r.changed_at,
        )
        for r in rows
    ]
