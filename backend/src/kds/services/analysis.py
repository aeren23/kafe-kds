"""ABC classification and read-only price-increase scenario service (G13, G14)."""

from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from kds.api.errors import AppError
from kds.core.abc import AbcInput, classify_abc
from kds.core.formulas import gross_qty
from kds.core.scenario import (
    ScenarioProductInput,
    ScenarioRecipeLine,
    ScenarioSummary,
    run_price_scenario,
)
from kds.db.models import Ingredient, Product, RecipeItem
from kds.services.demand import estimate_daily_demands
from kds.services.settings import get_param_bundle


@dataclass(frozen=True, slots=True)
class AbcItemSummary:
    """ABC analysis row enriched with ingredient metadata."""

    rank: int
    ingredient_id: int
    code: str
    name: str
    unit: str
    d_bar: float
    annual_demand: float
    unit_price: float
    annual_value: float
    share: float
    previous_cumulative_share: float
    cumulative_share: float
    abc_class: str


@dataclass(frozen=True, slots=True)
class AbcAnalysisSummary:
    """Complete ABC analysis response."""

    abc_a_limit: float
    abc_b_limit: float
    total_annual_value: float
    counts: dict[str, int]
    items: list[AbcItemSummary]


def get_abc_analysis(session: Session) -> AbcAnalysisSummary:
    """Run Pareto ABC classification using live demand estimates and unit prices."""
    params = get_param_bundle(session)
    ingredients = session.scalars(select(Ingredient).order_by(Ingredient.code)).all()
    if not ingredients:
        return AbcAnalysisSummary(
            abc_a_limit=params.abc_a,
            abc_b_limit=params.abc_b,
            total_annual_value=0.0,
            counts={"A": 0, "B": 0, "C": 0},
            items=[],
        )

    ing_by_code = {i.code: i for i in ingredients}
    demands = estimate_daily_demands(session, [i.id for i in ingredients])

    abc_inputs = [
        AbcInput(
            code=i.code,
            annual_demand=demands[i.id].d_bar * params.days_per_year,
            unit_price=i.unit_price,
        )
        for i in ingredients
    ]
    results = classify_abc(abc_inputs, abc_a=params.abc_a, abc_b=params.abc_b)

    items: list[AbcItemSummary] = []
    counts = {"A": 0, "B": 0, "C": 0}
    for idx, res in enumerate(results, start=1):
        ing = ing_by_code[res.code]
        counts[res.abc_class] += 1
        items.append(
            AbcItemSummary(
                rank=idx,
                ingredient_id=ing.id,
                code=ing.code,
                name=ing.name,
                unit=ing.unit.value,
                d_bar=demands[ing.id].d_bar,
                annual_demand=res.annual_demand,
                unit_price=ing.unit_price,
                annual_value=res.annual_value,
                share=res.share,
                previous_cumulative_share=res.previous_cumulative_share,
                cumulative_share=res.cumulative_share_incl,
                abc_class=res.abc_class,
            )
        )

    return AbcAnalysisSummary(
        abc_a_limit=params.abc_a,
        abc_b_limit=params.abc_b,
        total_annual_value=sum(i.annual_value for i in items),
        counts=counts,
        items=items,
    )


def simulate_price_increase(
    session: Session,
    changes: list[tuple[int, float]],
    threshold: float | None = None,
) -> tuple[float, dict[int, Ingredient], ScenarioSummary, dict[str, bool]]:
    """Run read-only what-if price-increase scenario without touching stored prices."""
    if not changes:
        raise AppError(422, "VALIDATION", "En az bir ham madde fiyat değişimi belirtilmelidir.")

    params = get_param_bundle(session)
    eff_threshold = threshold if threshold is not None else params.critical_margin

    seen: set[int] = set()
    req_ids: list[int] = []
    for ing_id, _rate in changes:
        if ing_id in seen:
            raise AppError(
                422,
                "VALIDATION",
                f"Senaryoda aynı ham madde birden fazla yer alamaz: ingredient_id={ing_id}",
            )
        seen.add(ing_id)
        req_ids.append(ing_id)

    selected_ings = session.scalars(
        select(Ingredient).where(Ingredient.id.in_(req_ids))
    ).all()
    selected_by_id = {i.id: i for i in selected_ings}
    missing = sorted(seen - set(selected_by_id.keys()))
    if missing:
        raise AppError(404, "NOT_FOUND", f"Ham madde bulunamadı: {missing}")

    change_by_code = {selected_by_id[ing_id].code: rate for ing_id, rate in changes}

    products = session.scalars(
        select(Product)
        .options(selectinload(Product.recipe_items).selectinload(RecipeItem.ingredient))
        .order_by(Product.code)
    ).all()

    scenario_inputs = [
        ScenarioProductInput(
            code=p.code,
            name=p.name,
            menu_price=float(p.menu_price),
            lines=[
                ScenarioRecipeLine(
                    ingredient_code=r.ingredient.code,
                    gross_quantity=gross_qty(
                        float(r.net_quantity), float(r.ingredient.waste_rate)
                    ),
                    unit_price=r.ingredient.unit_price,
                )
                for r in p.recipe_items
            ],
        )
        for p in products
    ]

    summary = run_price_scenario(
        products=scenario_inputs,
        changes=change_by_code,
        vat_rate=params.vat_rate,
        critical_margin=eff_threshold,
    )
    active_by_code = {p.code: p.active for p in products}
    return eff_threshold, selected_by_id, summary, active_by_code
