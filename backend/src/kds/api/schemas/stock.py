"""Stock management Pydantic schemas."""

from __future__ import annotations

from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, Field, model_validator

from kds.api.schemas.sales import SuggestionBriefOut


class StockReceiptIn(BaseModel):
    ingredient_id: int
    quantity: float = Field(gt=0)
    received_date: date | None = None
    unit_price: float | None = Field(default=None, ge=0)
    purchase_suggestion_id: int | None = None
    note: str | None = None


class StockLotOut(BaseModel):
    id: int
    ingredient_id: int
    ingredient_code: str
    ingredient_name: str
    unit: str
    received_date: date
    expiry_date: date
    initial_quantity: float
    remaining_quantity: float
    unit_cost: float
    purchase_suggestion_id: int | None


class StockAdjustmentIn(BaseModel):
    ingredient_id: int
    type: Literal["WASTE", "COUNT"]
    quantity: float | None = Field(default=None, gt=0)
    counted_quantity: float | None = Field(default=None, ge=0)
    note: str | None = None

    @model_validator(mode="after")
    def _check_fields(self) -> StockAdjustmentIn:
        if self.type == "WASTE" and self.quantity is None:
            raise ValueError("WASTE işlemi için quantity zorunludur.")
        if self.type == "COUNT" and self.counted_quantity is None:
            raise ValueError("COUNT işlemi için counted_quantity zorunludur.")
        return self


class StockMovementOut(BaseModel):
    id: int
    ingredient_id: int
    ingredient_code: str
    ingredient_name: str
    lot_id: int | None
    sale_id: int | None
    type: str
    quantity: float
    occurred_at: datetime
    note: str | None


class StockAdjustmentOut(BaseModel):
    ingredient_id: int
    type: str
    delta_quantity: float
    movement: StockMovementOut | None
    new_suggestions: list[SuggestionBriefOut] = []


class UnmetDemandOut(BaseModel):
    id: int
    sale_id: int
    ingredient_id: int
    ingredient_code: str
    ingredient_name: str
    unit: str
    quantity: float
    occurred_at: datetime


class StockExpireIn(BaseModel):
    as_of: date | None = None


class ExpiredLotOut(BaseModel):
    lot_id: int
    ingredient_id: int
    ingredient_code: str
    expired_quantity: float
    expiry_date: date


class StockExpireOut(BaseModel):
    expired_count: int
    expired_lots: list[ExpiredLotOut]


class IngredientStockStatusOut(BaseModel):
    ingredient_id: int
    code: str
    name: str
    unit: str
    on_hand: float
    on_order: float
    ip: float
    d_bar: float
    d_bar_source: str
    sigma: float
    ss: float
    rop: float
    eoq: float
    eoq_capped: float
    capped: bool
    coverage_days: float | None
    status: str
    nearest_expiry: date | None
    lead_time_days: int
    shelf_life_days: int
    unit_price: float
    active: bool
