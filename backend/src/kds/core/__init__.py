"""Pure domain mathematical core (database-free)."""

from kds.core.abc import AbcInput, AbcResult, classify_abc
from kds.core.formulas import (
    breakeven_increase,
    coverage_days,
    daily_demand,
    eoq,
    eoq_capped,
    gross_qty,
    inventory_position,
    margin,
    net_price,
    order_up_to,
    product_cost,
    rop,
    safety_stock,
    sigma,
    total_cost,
)
from kds.core.policies import StockStatus, determine_stock_status, select_order_quantity
from kds.core.scenario import (
    ScenarioProductInput,
    ScenarioProductResult,
    ScenarioSummary,
    run_price_scenario,
)

__all__ = [
    "AbcInput",
    "AbcResult",
    "ScenarioProductInput",
    "ScenarioProductResult",
    "ScenarioSummary",
    "StockStatus",
    "breakeven_increase",
    "classify_abc",
    "coverage_days",
    "daily_demand",
    "determine_stock_status",
    "eoq",
    "eoq_capped",
    "gross_qty",
    "inventory_position",
    "margin",
    "net_price",
    "order_up_to",
    "product_cost",
    "rop",
    "run_price_scenario",
    "safety_stock",
    "select_order_quantity",
    "sigma",
    "total_cost",
]
