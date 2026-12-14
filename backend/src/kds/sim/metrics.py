"""Simulation metric dataclasses and aggregation helpers (A7)."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class IngredientSimMetrics:
    """30-day simulation outcome for a single ingredient in one replication."""

    code: str
    name: str
    unit_price: float
    stockout_days: int
    order_count: int
    ordering_cost: float
    holding_cost: float
    spoilage_cost: float
    total_cost: float
    spoiled_qty: float
    spoilage_value: float
    avg_on_hand: float
    avg_stock_value: float
    total_demand_qty: float
    fulfilled_qty: float
    unmet_qty: float
    unmet_value: float
    fill_rate: float


@dataclass(frozen=True, slots=True)
class ReplicationMetrics:
    """Aggregated 30-day outcome for one (scenario, rep, policy) run."""

    scenario: str
    rep: int
    seed: int
    policy: str
    total_stockout_days: int
    total_orders: int
    ordering_cost: float
    holding_cost: float
    spoilage_cost: float
    total_cost: float
    spoilage_value: float
    avg_stock_value: float
    total_demand_value: float
    fulfilled_value: float
    unmet_value: float
    fill_rate_value: float
    per_ingredient: list[IngredientSimMetrics]


def aggregate_replication(
    *,
    scenario: str,
    rep: int,
    seed: int,
    policy: str,
    items: list[IngredientSimMetrics],
) -> ReplicationMetrics:
    """Aggregate per-ingredient metrics into one replication summary."""
    tot_demand_val = sum(m.total_demand_qty * m.unit_price for m in items)
    fulfilled_val = sum(m.fulfilled_qty * m.unit_price for m in items)
    unmet_val = sum(m.unmet_value for m in items)
    fill_rate_val = (fulfilled_val / tot_demand_val) if tot_demand_val > 0.0 else 1.0

    return ReplicationMetrics(
        scenario=scenario,
        rep=rep,
        seed=seed,
        policy=policy,
        total_stockout_days=sum(m.stockout_days for m in items),
        total_orders=sum(m.order_count for m in items),
        ordering_cost=sum(m.ordering_cost for m in items),
        holding_cost=sum(m.holding_cost for m in items),
        spoilage_cost=sum(m.spoilage_cost for m in items),
        total_cost=sum(m.total_cost for m in items),
        spoilage_value=sum(m.spoilage_value for m in items),
        avg_stock_value=sum(m.avg_stock_value for m in items),
        total_demand_value=tot_demand_val,
        fulfilled_value=fulfilled_val,
        unmet_value=unmet_val,
        fill_rate_value=fill_rate_val,
        per_ingredient=items,
    )
