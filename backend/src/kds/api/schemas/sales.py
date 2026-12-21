"""Sales Pydantic schemas."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field, field_validator, model_validator


class SaleItemIn(BaseModel):
    product_id: int | None = None
    product_code: str | None = None
    quantity: int = Field(gt=0)

    @field_validator("product_code", mode="before")
    @classmethod
    def _strip_product_code(cls, v: object) -> object:
        if isinstance(v, str):
            stripped = v.strip()
            return stripped or None
        return v

    @model_validator(mode="after")
    def _check_identifier(self) -> SaleItemIn:
        if self.product_id is None and not self.product_code:
            raise ValueError("product_id veya product_code verilmelidir.")
        return self


class SaleCreateIn(BaseModel):
    sold_at: datetime | None = None
    items: list[SaleItemIn] = Field(min_length=1)


class DeductionOut(BaseModel):
    ingredient_id: int
    ingredient_code: str
    ingredient_name: str
    unit: str
    quantity: float


class SuggestionBriefOut(BaseModel):
    id: int
    ingredient_id: int
    ingredient_code: str
    ingredient_name: str
    quantity: float
    status: str
    reason: str


class SaleResultOut(BaseModel):
    sale_id: int
    sold_at: datetime
    total_amount: float
    deductions: list[DeductionOut]
    new_suggestions: list[SuggestionBriefOut]
    warnings: list[str]


class SaleItemDetailOut(BaseModel):
    product_id: int
    product_code: str
    product_name: str
    quantity: int
    unit_price: float
    unit_cost: float


class SaleOut(BaseModel):
    id: int
    sold_at: datetime
    total_amount: float
    source: str
    items: list[SaleItemDetailOut]
