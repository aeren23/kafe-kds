"""Ingredient and price-history Pydantic schemas."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field, field_validator


def _strip_text(value: object) -> object:
    if isinstance(value, str):
        return value.strip()
    return value


class IngredientCreate(BaseModel):
    code: str = Field(min_length=1, max_length=32)
    name: str = Field(min_length=1, max_length=120)
    unit: Literal["ml", "g", "set"]
    package_size: float = Field(gt=0)
    package_price: float = Field(ge=0)
    waste_rate: float = Field(ge=0, lt=1)
    lead_time_days: int = Field(ge=0)
    order_cost: float = Field(ge=0)
    shelf_life_days: int = Field(ge=1)
    active: bool = True

    @field_validator("code", "name", mode="before")
    @classmethod
    def _strip_required(cls, v: object) -> object:
        return _strip_text(v)


class IngredientUpdate(BaseModel):
    code: str | None = Field(default=None, min_length=1, max_length=32)
    name: str | None = Field(default=None, min_length=1, max_length=120)
    unit: Literal["ml", "g", "set"] | None = None
    package_size: float | None = Field(default=None, gt=0)
    package_price: float | None = Field(default=None, ge=0)
    waste_rate: float | None = Field(default=None, ge=0, lt=1)
    lead_time_days: int | None = Field(default=None, ge=0)
    order_cost: float | None = Field(default=None, ge=0)
    shelf_life_days: int | None = Field(default=None, ge=1)
    active: bool | None = None

    @field_validator("code", "name", mode="before")
    @classmethod
    def _strip_optional(cls, v: object) -> object:
        return _strip_text(v)


class IngredientOut(BaseModel):
    id: int
    code: str
    name: str
    unit: str
    package_size: float
    package_price: float
    unit_price: float
    waste_rate: float
    lead_time_days: int
    order_cost: float
    shelf_life_days: int
    active: bool
    created_at: datetime


class AffectedProductOut(BaseModel):
    product_id: int
    code: str
    name: str
    old_cost: float
    new_cost: float
    old_margin: float
    new_margin: float
    below_threshold: bool


class IngredientUpdateOut(IngredientOut):
    affected_products: list[AffectedProductOut] = []


class PriceHistoryOut(BaseModel):
    id: int
    ingredient_id: int
    old_unit_price: float
    new_unit_price: float
    old_package_price: float
    new_package_price: float
    old_package_size: float
    new_package_size: float
    changed_at: datetime


class PriceHistoryItemOut(PriceHistoryOut):
    ingredient_code: str
    ingredient_name: str
