"""Product, recipe, and costing Pydantic schemas."""

from __future__ import annotations

from pydantic import BaseModel, Field, field_validator


def _strip_text(value: object) -> object:
    if isinstance(value, str):
        return value.strip()
    return value


class ProductCreate(BaseModel):
    code: str = Field(min_length=1, max_length=32)
    name: str = Field(min_length=1, max_length=120)
    menu_price: float = Field(ge=0)
    planned_daily_sales: float = Field(ge=0, default=0.0)
    active: bool = True

    @field_validator("code", "name", mode="before")
    @classmethod
    def _strip_required(cls, v: object) -> object:
        return _strip_text(v)


class ProductUpdate(BaseModel):
    code: str | None = Field(default=None, min_length=1, max_length=32)
    name: str | None = Field(default=None, min_length=1, max_length=120)
    menu_price: float | None = Field(default=None, ge=0)
    planned_daily_sales: float | None = Field(default=None, ge=0)
    active: bool | None = None

    @field_validator("code", "name", mode="before")
    @classmethod
    def _strip_optional(cls, v: object) -> object:
        return _strip_text(v)


class ProductOut(BaseModel):
    id: int
    code: str
    name: str
    menu_price: float
    planned_daily_sales: float
    active: bool


class RecipeItemIn(BaseModel):
    ingredient_id: int
    net_quantity: float = Field(gt=0)


class RecipeReplaceIn(BaseModel):
    items: list[RecipeItemIn]


class RecipePreviewIn(BaseModel):
    menu_price: float = Field(ge=0)
    items: list[RecipeItemIn]


class RecipeLineOut(BaseModel):
    ingredient_id: int
    ingredient_code: str
    ingredient_name: str
    unit: str
    net_quantity: float
    waste_rate: float
    gross_quantity: float
    unit_price: float
    line_cost: float


class RecipeDetailOut(BaseModel):
    product_id: int
    product_code: str
    product_name: str
    menu_price: float
    net_price: float
    cost: float
    margin: float
    below_threshold: bool
    lines: list[RecipeLineOut]


class ProductCostOut(BaseModel):
    id: int
    code: str
    name: str
    menu_price: float
    net_price: float
    cost: float
    margin: float
    below_threshold: bool
    has_recipe: bool
    active: bool


class ProductCostListOut(BaseModel):
    threshold: float
    items: list[ProductCostOut]
