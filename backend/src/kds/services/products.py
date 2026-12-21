"""Product and recipe management service."""

from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy import delete, select
from sqlalchemy.orm import Session, selectinload

from kds.api.errors import AppError
from kds.core.formulas import gross_qty, margin, net_price, product_cost
from kds.db.models import Ingredient, Product, RecipeItem, SaleItem
from kds.services.costing import (
    ProductCostSummary,
    RecipeLineCost,
    compute_recipe_lines_and_cost,
)
from kds.services.settings import get_param_bundle


@dataclass(frozen=True, slots=True)
class RecipeDetail:
    """Product recipe with computed line costs and aggregate margin."""

    product_id: int
    product_code: str
    product_name: str
    menu_price: float
    net_price: float
    cost: float
    margin: float
    below_threshold: bool
    lines: list[RecipeLineCost]


def list_products(session: Session, active_only: bool = False) -> list[Product]:
    """List products ordered by code."""
    stmt = select(Product).order_by(Product.code)
    if active_only:
        stmt = stmt.where(Product.active.is_(True))
    return list(session.scalars(stmt).all())


def get_product(session: Session, product_id: int) -> Product:
    """Fetch a product by ID or raise 404."""
    prod = session.scalar(
        select(Product)
        .where(Product.id == product_id)
        .options(selectinload(Product.recipe_items).selectinload(RecipeItem.ingredient))
    )
    if prod is None:
        raise AppError(404, "NOT_FOUND", f"Ürün bulunamadı: id={product_id}")
    return prod


def create_product(
    session: Session,
    *,
    code: str,
    name: str,
    menu_price: float,
    planned_daily_sales: float,
    active: bool = True,
) -> Product:
    """Create a menu product."""
    if session.scalar(select(Product).where(Product.code == code)) is not None:
        raise AppError(409, "DUPLICATE_CODE", f"Bu ürün kodu zaten var: {code}")

    prod = Product(
        code=code,
        name=name,
        menu_price=menu_price,
        planned_daily_sales=planned_daily_sales,
        active=active,
    )
    session.add(prod)
    session.commit()
    session.refresh(prod)
    return prod


def update_product(session: Session, product_id: int, updates: dict) -> Product:
    """Update product fields."""
    prod = get_product(session, product_id)
    if "code" in updates and updates["code"] is not None and updates["code"] != prod.code:
        if session.scalar(select(Product).where(Product.code == updates["code"])) is not None:
            raise AppError(409, "DUPLICATE_CODE", f"Bu ürün kodu zaten var: {updates['code']}")
    for k, v in updates.items():
        if v is not None:
            setattr(prod, k, v)
    session.commit()
    session.refresh(prod)
    return prod


def delete_product(session: Session, product_id: int) -> None:
    """Delete a product if it has never been sold (cascades recipe items)."""
    prod = get_product(session, product_id)
    if session.scalar(select(SaleItem.id).where(SaleItem.product_id == prod.id).limit(1)):
        raise AppError(
            409,
            "INVALID_STATE",
            "Satış geçmişi olan ürün silinemez. Bunun yerine active=false ile pasife alın.",
        )
    session.delete(prod)
    session.commit()


def _build_recipe_detail(session: Session, prod: Product) -> RecipeDetail:
    params = get_param_bundle(session)
    lines, summary = compute_recipe_lines_and_cost(prod, params.vat_rate, params.critical_margin)
    return RecipeDetail(
        product_id=summary.id,
        product_code=summary.code,
        product_name=summary.name,
        menu_price=summary.menu_price,
        net_price=summary.net_price,
        cost=summary.cost,
        margin=summary.margin,
        below_threshold=summary.below_threshold,
        lines=lines,
    )


def get_recipe(session: Session, product_id: int) -> RecipeDetail:
    """Return product recipe with computed gross quantities, costs, and margin."""
    prod = get_product(session, product_id)
    return _build_recipe_detail(session, prod)


def replace_recipe(
    session: Session,
    product_id: int,
    items: list[tuple[int, float]],
) -> RecipeDetail:
    """Replace all recipe lines for a product."""
    prod = get_product(session, product_id)
    seen_ing: set[int] = set()
    for ing_id, _qty in items:
        if ing_id in seen_ing:
            raise AppError(
                422,
                "VALIDATION",
                f"Reçetede aynı ham madde birden fazla yer alamaz: ingredient_id={ing_id}",
            )
        seen_ing.add(ing_id)

    if seen_ing:
        found = set(
            session.scalars(select(Ingredient.id).where(Ingredient.id.in_(seen_ing))).all()
        )
        missing = sorted(seen_ing - found)
        if missing:
            raise AppError(404, "NOT_FOUND", f"Ham madde bulunamadı: {missing}")

    session.execute(delete(RecipeItem).where(RecipeItem.product_id == product_id))
    session.flush()
    for ing_id, net_q in items:
        session.add(
            RecipeItem(
                product_id=product_id,
                ingredient_id=ing_id,
                net_quantity=net_q,
            )
        )
    session.commit()
    session.expire(prod)
    refreshed = get_product(session, product_id)
    return _build_recipe_detail(session, refreshed)


def preview_recipe(
    session: Session,
    menu_price: float,
    items: list[tuple[int, float]],
) -> tuple[list[RecipeLineCost], ProductCostSummary]:
    """Compute recipe line breakdown and margin without persisting changes."""
    params = get_param_bundle(session)
    seen_ing: set[int] = set()
    for ing_id, _ in items:
        if ing_id in seen_ing:
            raise AppError(
                422,
                "VALIDATION",
                f"Reçetede aynı ham madde birden fazla yer alamaz: ingredient_id={ing_id}",
            )
        seen_ing.add(ing_id)

    ing_map: dict[int, Ingredient] = {}
    if seen_ing:
        rows = session.scalars(select(Ingredient).where(Ingredient.id.in_(seen_ing))).all()
        ing_map = {r.id: r for r in rows}
        missing = sorted(seen_ing - set(ing_map.keys()))
        if missing:
            raise AppError(404, "NOT_FOUND", f"Ham madde bulunamadı: {missing}")

    lines: list[RecipeLineCost] = []
    for ing_id, net_q in items:
        ing = ing_map[ing_id]
        w_rate = float(ing.waste_rate)
        g_q = gross_qty(net_q, w_rate)
        u_price = ing.unit_price
        lines.append(
            RecipeLineCost(
                ingredient_id=ing.id,
                ingredient_code=ing.code,
                ingredient_name=ing.name,
                unit=ing.unit.value,
                net_quantity=net_q,
                waste_rate=w_rate,
                gross_quantity=g_q,
                unit_price=u_price,
                line_cost=g_q * u_price,
            )
        )

    c_val = product_cost((ln.gross_quantity, ln.unit_price) for ln in lines)
    p_net = net_price(menu_price, params.vat_rate)
    m_val = margin(p_net, c_val)
    summary = ProductCostSummary(
        id=0,
        code="PREVIEW",
        name="Önizleme",
        menu_price=menu_price,
        net_price=p_net,
        cost=c_val,
        margin=m_val,
        below_threshold=len(lines) > 0 and (m_val < params.critical_margin),
        has_recipe=len(lines) > 0,
        active=True,
    )
    return lines, summary
