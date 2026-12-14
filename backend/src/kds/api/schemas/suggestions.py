"""Purchase suggestions Pydantic schemas."""

from __future__ import annotations

from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, Field


class PurchaseSuggestionOut(BaseModel):
    id: int
    ingredient_id: int
    ingredient_code: str
    ingredient_name: str
    unit: str
    quantity: float
    status: str
    reason: str
    rop_at_creation: float
    ip_at_creation: float
    created_at: datetime
    decided_at: datetime | None
    expected_delivery: date | None
    received_at: datetime | None


class SuggestionDecisionIn(BaseModel):
    decision: Literal["approve", "reject"]
    quantity: float | None = Field(default=None, gt=0)


class EvaluateReordersOut(BaseModel):
    created_count: int
    created: list[PurchaseSuggestionOut]
