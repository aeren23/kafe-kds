"""Daily consumption estimation service (planned vs. 14-28 day moving average)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, time, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from kds.core.formulas import daily_demand, gross_qty, sigma
from kds.db.models import (
    Ingredient,
    MovementType,
    Product,
    Sale,
    StockMovement,
    UnmetDemand,
)
from kds.services.settings import get_param_bundle


@dataclass(frozen=True, slots=True)
class DemandEstimate:
    """Estimated daily consumption and standard deviation for one ingredient."""

    ingredient_id: int
    d_bar: float
    sigma: float
    source: str  # "planned" or "moving_average"
    window_days: int


def estimate_daily_demands(
    session: Session,
    ingredient_ids: list[int] | None = None,
    as_of: date | None = None,
) -> dict[int, DemandEstimate]:
    """Estimate d_bar_j and sigma_j for requested (or all) ingredients.

    Uses planned daily sales during the first < ma_min_days (14) days of sales history,
    then switches to a moving average over min(elapsed_days, ma_max_days=28) calendar days
    combining fulfilled SALE deductions and recorded UnmetDemand.
    """
    params = get_param_bundle(session)

    stmt = select(Ingredient).order_by(Ingredient.code)
    if ingredient_ids is not None:
        stmt = stmt.where(Ingredient.id.in_(ingredient_ids))
    ingredients = session.scalars(stmt).all()
    if not ingredients:
        return {}

    sale_range_stmt = select(func.min(Sale.sold_at), func.max(Sale.sold_at))
    if as_of is not None:
        sale_range_stmt = sale_range_stmt.where(Sale.sold_at <= datetime.combine(as_of, time.max))
    min_dt, max_dt = session.execute(sale_range_stmt).one()

    use_ma = False
    window_days = 0
    window_start: datetime | None = None
    window_end: datetime | None = None

    if min_dt is not None and max_dt is not None:
        first_date = min_dt.date()
        ref_date = max_dt.date()
        elapsed_days = (ref_date - first_date).days + 1
        if elapsed_days >= params.ma_min_days:
            use_ma = True
            window_days = min(elapsed_days, params.ma_max_days)
            start_d = ref_date - timedelta(days=window_days - 1)
            window_start = datetime.combine(start_d, time.min)
            window_end = datetime.combine(ref_date, time.max)

    if use_ma and window_start is not None and window_end is not None:
        ing_ids = [i.id for i in ingredients]
        sold_rows = session.execute(
            select(
                StockMovement.ingredient_id,
                func.coalesce(func.sum(func.abs(StockMovement.quantity)), 0),
            )
            .where(
                StockMovement.ingredient_id.in_(ing_ids),
                StockMovement.type == MovementType.SALE,
                StockMovement.occurred_at >= window_start,
                StockMovement.occurred_at <= window_end,
            )
            .group_by(StockMovement.ingredient_id)
        ).all()
        sold_map = {int(r[0]): float(r[1]) for r in sold_rows}

        unmet_rows = session.execute(
            select(
                UnmetDemand.ingredient_id,
                func.coalesce(func.sum(UnmetDemand.quantity), 0),
            )
            .where(
                UnmetDemand.ingredient_id.in_(ing_ids),
                UnmetDemand.occurred_at >= window_start,
                UnmetDemand.occurred_at <= window_end,
            )
            .group_by(UnmetDemand.ingredient_id)
        ).all()
        unmet_map = {int(r[0]): float(r[1]) for r in unmet_rows}

        result: dict[int, DemandEstimate] = {}
        for ing in ingredients:
            total = sold_map.get(ing.id, 0.0) + unmet_map.get(ing.id, 0.0)
            d_bar = total / float(window_days)
            result[ing.id] = DemandEstimate(
                ingredient_id=ing.id,
                d_bar=d_bar,
                sigma=sigma(params.cv, d_bar),
                source="moving_average",
                window_days=window_days,
            )
        return result

    # Planned demand fallback (< 14 days of sales history)
    products = session.scalars(
        select(Product)
        .where(Product.active.is_(True))
        .options(selectinload(Product.recipe_items))
    ).all()
    usage_by_ing: dict[int, list[tuple[float, float]]] = {i.id: [] for i in ingredients}
    waste_by_ing = {i.id: float(i.waste_rate) for i in ingredients}

    for prod in products:
        s_i = float(prod.planned_daily_sales)
        if s_i <= 0.0:
            continue
        for item in prod.recipe_items:
            if item.ingredient_id in usage_by_ing:
                b_ij = gross_qty(float(item.net_quantity), waste_by_ing[item.ingredient_id])
                usage_by_ing[item.ingredient_id].append((s_i, b_ij))

    result = {}
    for ing in ingredients:
        d_bar = daily_demand(usage_by_ing.get(ing.id, []))
        result[ing.id] = DemandEstimate(
            ingredient_id=ing.id,
            d_bar=d_bar,
            sigma=sigma(params.cv, d_bar),
            source="planned",
            window_days=0,
        )
    return result
