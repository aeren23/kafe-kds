"""ABC analysis and price-increase scenario Pydantic schemas (G13, G14)."""

from __future__ import annotations

from pydantic import BaseModel, Field


class AbcItemOut(BaseModel):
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


class ParetoPointOut(BaseModel):
    code: str
    name: str
    annual_value: float
    cumulative_share: float
    abc_class: str


class AbcAnalysisOut(BaseModel):
    abc_a_limit: float
    abc_b_limit: float
    total_annual_value: float
    counts: dict[str, int]
    items: list[AbcItemOut]
    pareto: list[ParetoPointOut]


class PriceChangeIn(BaseModel):
    ingredient_id: int
    rate: float = Field(gt=-1.0, description="Oransal değişim (ör. %20 zam için 0.20)")


class PriceScenarioIn(BaseModel):
    changes: list[PriceChangeIn] = Field(min_length=1)
    threshold: float | None = Field(default=None, ge=0.0, lt=1.0)
    only_affected: bool = False


class AppliedChangeOut(BaseModel):
    ingredient_id: int
    ingredient_code: str
    ingredient_name: str
    rate: float
    current_unit_price: float
    new_unit_price: float


class ScenarioProductOut(BaseModel):
    code: str
    name: str
    active: bool
    affected: bool
    current_cost: float
    new_cost: float
    net_sale_price: float
    current_margin: float
    new_margin: float
    change_pp: float
    below_threshold: bool
    breakeven_increases: dict[str, float | None]


class PriceScenarioOut(BaseModel):
    threshold: float
    read_only: bool = True
    applied_changes: list[AppliedChangeOut]
    affected_count: int
    below_count: int
    items: list[ScenarioProductOut]
