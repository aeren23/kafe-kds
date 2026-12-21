"""Product costing and margin calculation service."""

from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from kds.core.formulas import gross_qty, margin, net_price, product_cost
from kds.db.models import Product, RecipeItem
from kds.services.settings import get_param_bundle


@dataclass(frozen=True, slots=True)
class RecipeLineCost:
    """Computed cost details for a single recipe line."""

    ingredient_id: int
    ingredient_code: str
    ingredient_name: str
    unit: str
    net_quantity: float
    waste_rate: float
    gross_quantity: float
    unit_price: float
    line_cost: float


@dataclass(frozen=True, slots=True)
class ProductCostSummary:
    """Computed cost and margin summary for a product."""

    id: int
    code: str
    name: str
    menu_price: float
    net_price: float
    cost: float
    margin: float
    below_threshold: bool
    has_recipe: bool
    active: bool


def compute_recipe_lines_and_cost(
    product: Product,
    vat_rate: float,
    critical_margin: float,
) -> tuple[list[RecipeLineCost], ProductCostSummary]:
    """Compute recipe line breakdown and aggregate cost/margin for a product."""
    lines: list[RecipeLineCost] = []
    for item in sorted(product.recipe_items, key=lambda r: r.ingredient.code):
        ing = item.ingredient
        net_q = float(item.net_quantity)
        w_rate = float(ing.waste_rate)
        g_q = gross_qty(net_q, w_rate)
        u_price = ing.unit_price
        l_cost = g_q * u_price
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
                line_cost=l_cost,
            )
        )

    c_val = product_cost((ln.gross_quantity, ln.unit_price) for ln in lines)
    p_net = net_price(float(product.menu_price), vat_rate)
    m_val = margin(p_net, c_val)
    has_recipe = len(lines) > 0
    summary = ProductCostSummary(
        id=product.id,
        code=product.code,
        name=product.name,
        menu_price=float(product.menu_price),
        net_price=p_net,
        cost=c_val,
        margin=m_val,
        below_threshold=has_recipe and (m_val < critical_margin),
        has_recipe=has_recipe,
        active=product.active,
    )
    return lines, summary


def list_product_costs(
    session: Session, threshold: float | None = None
) -> tuple[float, list[ProductCostSummary]]:
    """Compute live costs and margins for all products."""
    params = get_param_bundle(session)
    eff_threshold = threshold if threshold is not None else params.critical_margin
    products = session.scalars(
        select(Product)
        .options(selectinload(Product.recipe_items).selectinload(RecipeItem.ingredient))
        .order_by(Product.code)
    ).all()
    summaries = [
        compute_recipe_lines_and_cost(prod, params.vat_rate, eff_threshold)[1]
        for prod in products
    ]
    return eff_threshold, summaries
