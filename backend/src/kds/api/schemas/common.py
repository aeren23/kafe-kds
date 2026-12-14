"""Common API schemas."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel


class ErrorDetail(BaseModel):
    code: str
    message: str
    items: list[dict[str, Any]] = []


class ErrorResponse(BaseModel):
    detail: ErrorDetail


class HealthOut(BaseModel):
    status: str
    database: str
