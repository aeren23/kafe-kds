"""FastAPI application entrypoint."""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from kds.api.errors import register_exception_handlers
from kds.api.routers import (
    admin,
    analysis,
    dashboard,
    data,
    health,
    ingredients,
    products,
    sales,
    settings,
    stock,
    suggestions,
)
from kds.config import get_settings


def create_app() -> FastAPI:
    """Build and configure the FastAPI application."""
    cfg = get_settings()
    app = FastAPI(
        title="Kafe KDS API",
        version="0.1.0",
        description="Dinamik Reçete, Stok ve Maliyet Yönetimi Karar Destek Sistemi REST API",
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=cfg.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    register_exception_handlers(app)

    app.include_router(health.router)
    app.include_router(settings.router)
    app.include_router(ingredients.router)
    app.include_router(products.router)
    app.include_router(sales.router)
    app.include_router(stock.router)
    app.include_router(suggestions.router)
    app.include_router(dashboard.router)
    app.include_router(data.router)
    app.include_router(analysis.analysis_router)
    app.include_router(analysis.scenarios_router)
    app.include_router(admin.router)

    return app


app = create_app()
