"""Settings Pydantic schemas."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class SettingsOut(BaseModel):
    service_level: float
    z: float
    holding_rate: float
    critical_margin: float
    abc_a: float
    abc_b: float
    days_per_year: int
    vat_rate: float
    cv: float
    review_period_days: int
    ma_min_days: int
    ma_max_days: int
    order_policy: Literal["shelf_life_capped", "eoq"]


class SettingsUpdate(BaseModel):
    service_level: float | None = Field(default=None, gt=0, lt=1)
    z: float | None = Field(default=None, gt=0)
    holding_rate: float | None = Field(default=None, ge=0)
    critical_margin: float | None = Field(default=None, ge=0, lt=1)
    abc_a: float | None = Field(default=None, gt=0, lt=1)
    abc_b: float | None = Field(default=None, gt=0, lt=1)
    days_per_year: int | None = Field(default=None, ge=1)
    vat_rate: float | None = Field(default=None, ge=0, lt=1)
    cv: float | None = Field(default=None, ge=0)
    review_period_days: int | None = Field(default=None, ge=1)
    ma_min_days: int | None = Field(default=None, ge=1)
    ma_max_days: int | None = Field(default=None, ge=1)
    order_policy: Literal["shelf_life_capped", "eoq"] | None = None
