"""Structured API error types and FastAPI exception handlers."""

from __future__ import annotations

from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import IntegrityError


class AppError(Exception):
    """Domain/service error mapped to a structured JSON response."""

    def __init__(
        self,
        status_code: int,
        code: str,
        message: str,
        items: list[dict[str, Any]] | None = None,
    ) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.code = code
        self.message = message
        self.items = items or []


def register_exception_handlers(app: FastAPI) -> None:
    """Register unified exception handlers on the FastAPI app."""

    @app.exception_handler(AppError)
    async def handle_app_error(_request: Request, exc: AppError) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content={
                "detail": {
                    "code": exc.code,
                    "message": exc.message,
                    "items": exc.items,
                }
            },
        )

    @app.exception_handler(RequestValidationError)
    async def handle_validation_error(
        _request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        items = [
            {
                "loc": [str(part) for part in err.get("loc", [])],
                "message": err.get("msg", ""),
                "type": err.get("type", ""),
            }
            for err in exc.errors()
        ]
        return JSONResponse(
            status_code=422,
            content={
                "detail": {
                    "code": "VALIDATION",
                    "message": "İstek verisi doğrulama kurallarını sağlamıyor.",
                    "items": items,
                }
            },
        )

    @app.exception_handler(IntegrityError)
    async def handle_integrity_error(_request: Request, exc: IntegrityError) -> JSONResponse:
        msg = str(exc.orig) if exc.orig else str(exc)
        is_unique = "unique" in msg.lower() or "duplicate" in msg.lower()
        code = "DUPLICATE_CODE" if is_unique else "INVALID_STATE"
        return JSONResponse(
            status_code=409,
            content={
                "detail": {
                    "code": code,
                    "message": "Veritabanı bütünlük veya tekillik kısıtı ihlal edildi.",
                    "items": [],
                }
            },
        )
