"""Dashboard and data import/export Pydantic schemas."""

from __future__ import annotations

from datetime import date

from pydantic import BaseModel

from kds.api.schemas.products import ProductCostOut
from kds.api.schemas.stock import IngredientStockStatusOut
from kds.api.schemas.suggestions import PurchaseSuggestionOut


class ExpiringLotOut(BaseModel):
    lot_id: int
    ingredient_id: int
    ingredient_code: str
    ingredient_name: str
    unit: str
    remaining_quantity: float
    expiry_date: date
    days_remaining: int


class DashboardCountsOut(BaseModel):
    critical: int
    reorder: int
    pending_suggestions: int
    margin_warnings: int
    today_sales_units: int
    today_revenue: float


class DashboardOut(BaseModel):
    as_of: date
    threshold: float
    counts: DashboardCountsOut
    critical_stocks: list[IngredientStockStatusOut]
    reorder_stocks: list[IngredientStockStatusOut]
    stock_alerts: list[IngredientStockStatusOut]
    pending_suggestions: list[PurchaseSuggestionOut]
    margin_warnings: list[ProductCostOut]
    expiring_lots: list[ExpiringLotOut]


class ImportSalesOut(BaseModel):
    rows_processed: int
    sales_created: int
    total_units_sold: int
    unmet_records_count: int
    unmet_by_ingredient: dict[str, float]
