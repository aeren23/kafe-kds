"""ABC analysis and read-only price-increase scenario routers (G13, G14)."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from kds.api.deps import get_db
from kds.api.rounding import r_money, r_qty, r_rate, r_unit_price
from kds.api.schemas.analysis import (
    AbcAnalysisOut,
    AbcItemOut,
    AppliedChangeOut,
    ParetoPointOut,
    PriceScenarioIn,
    PriceScenarioOut,
    ScenarioProductOut,
)
from kds.services import analysis as analysis_svc

analysis_router = APIRouter(prefix="/analysis", tags=["analysis"])
scenarios_router = APIRouter(prefix="/scenarios", tags=["scenarios"])


@analysis_router.get("/abc", response_model=AbcAnalysisOut)
def get_abc(db: Session = Depends(get_db)) -> AbcAnalysisOut:
    """Return ABC inventory classification and Pareto chart series."""
    summary = analysis_svc.get_abc_analysis(db)
    items = [
        AbcItemOut(
            rank=it.rank,
            ingredient_id=it.ingredient_id,
            code=it.code,
            name=it.name,
            unit=it.unit,
            d_bar=r_qty(it.d_bar),
            annual_demand=r_qty(it.annual_demand),
            unit_price=r_unit_price(it.unit_price),
            annual_value=r_money(it.annual_value),
            share=r_rate(it.share),
            previous_cumulative_share=r_rate(it.previous_cumulative_share),
            cumulative_share=r_rate(it.cumulative_share),
            abc_class=it.abc_class,
        )
        for it in summary.items
    ]
    pareto = [
        ParetoPointOut(
            code=it.code,
            name=it.name,
            annual_value=it.annual_value,
            cumulative_share=it.cumulative_share,
            abc_class=it.abc_class,
        )
        for it in items
    ]
    return AbcAnalysisOut(
        abc_a_limit=r_rate(summary.abc_a_limit),
        abc_b_limit=r_rate(summary.abc_b_limit),
        total_annual_value=r_money(summary.total_annual_value),
        counts=summary.counts,
        items=items,
        pareto=pareto,
    )


@scenarios_router.post("/price-increase", response_model=PriceScenarioOut)
def post_price_increase_scenario(
    payload: PriceScenarioIn, db: Session = Depends(get_db)
) -> PriceScenarioOut:
    """Run read-only price-increase what-if scenario without mutating the database."""
    changes_pairs = [(c.ingredient_id, c.rate) for c in payload.changes]
    threshold, selected_by_id, summary, active_by_code = analysis_svc.simulate_price_increase(
        db,
        changes=changes_pairs,
        threshold=payload.threshold,
    )

    applied = [
        AppliedChangeOut(
            ingredient_id=ing_id,
            ingredient_code=selected_by_id[ing_id].code,
            ingredient_name=selected_by_id[ing_id].name,
            rate=r_rate(rate),
            current_unit_price=r_unit_price(selected_by_id[ing_id].unit_price),
            new_unit_price=r_unit_price(selected_by_id[ing_id].unit_price * (1.0 + rate)),
        )
        for ing_id, rate in changes_pairs
    ]

    out_items = []
    for res in summary.results:
        if payload.only_affected and not res.affected:
            continue
        out_items.append(
            ScenarioProductOut(
                code=res.code,
                name=res.name,
                active=active_by_code.get(res.code, True),
                affected=res.affected,
                current_cost=r_money(res.current_cost),
                new_cost=r_money(res.new_cost),
                net_sale_price=r_money(res.net_sale_price),
                current_margin=r_rate(res.current_margin),
                new_margin=r_rate(res.new_margin),
                change_pp=round(res.change_pp, 2),
                below_threshold=res.below_threshold,
                breakeven_increases={
                    code: (r_rate(val) if val is not None else None)
                    for code, val in res.breakeven_increases.items()
                },
            )
        )

    return PriceScenarioOut(
        threshold=r_rate(threshold),
        read_only=True,
        applied_changes=applied,
        affected_count=summary.affected_count,
        below_count=summary.below_count,
        items=out_items,
    )
