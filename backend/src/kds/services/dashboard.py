"""Dashboard aggregation service (G11)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from kds.clock import today
from kds.db.models import PurchaseSuggestion, StockLot, SuggestionStatus
from kds.services.costing import ProductCostSummary, list_product_costs
from kds.services.stock import IngredientStockStatus, get_stock_status


@dataclass(frozen=True, slots=True)
class ExpiringLotInfo:
    """Lot expiring within the alert window."""

    lot_id: int
    ingredient_id: int
    ingredient_code: str
    ingredient_name: str
    unit: str
    remaining_quantity: float
    expiry_date: date
    days_remaining: int


@dataclass(frozen=True, slots=True)
class DashboardSummary:
    """Single-page dashboard payload."""

    as_of: date
    critical_count: int
    pending_suggestions_count: int
    margin_warnings_count: int
    threshold: float
    critical_stocks: list[IngredientStockStatus]
    pending_suggestions: list[PurchaseSuggestion]
    margin_warnings: list[ProductCostSummary]
    expiring_lots: list[ExpiringLotInfo]


def get_dashboard(
    session: Session,
    threshold: float | None = None,
    as_of: date | None = None,
) -> DashboardSummary:
    """Aggregate critical stocks, pending suggestions, margin alerts, and expiring lots."""
    eff_date = as_of or today()
    statuses = get_stock_status(session, as_of=eff_date)
    eff_threshold, product_costs = list_product_costs(session, threshold=threshold)

    critical_stocks = [s for s in statuses if s.status == "CRITICAL"]
    critical_stocks.sort(
        key=lambda s: (s.coverage_days if s.coverage_days is not None else 1e9, s.code)
    )

    margin_warnings = [p for p in product_costs if p.below_threshold]

    pending = list(
        session.scalars(
            select(PurchaseSuggestion)
            .where(PurchaseSuggestion.status == SuggestionStatus.PENDING)
            .options(selectinload(PurchaseSuggestion.ingredient))
            .order_by(PurchaseSuggestion.created_at.desc(), PurchaseSuggestion.id.desc())
        ).all()
    )

    cutoff = eff_date + timedelta(days=2)
    lots = session.scalars(
        select(StockLot)
        .options(selectinload(StockLot.ingredient))
        .where(
            StockLot.remaining_quantity > 0,
            StockLot.expiry_date > eff_date,
            StockLot.expiry_date <= cutoff,
        )
        .order_by(StockLot.expiry_date.asc(), StockLot.id.asc())
    ).all()

    expiring = [
        ExpiringLotInfo(
            lot_id=lot.id,
            ingredient_id=lot.ingredient_id,
            ingredient_code=lot.ingredient.code,
            ingredient_name=lot.ingredient.name,
            unit=lot.ingredient.unit.value,
            remaining_quantity=float(lot.remaining_quantity),
            expiry_date=lot.expiry_date,
            days_remaining=(lot.expiry_date - eff_date).days,
        )
        for lot in lots
    ]

    return DashboardSummary(
        as_of=eff_date,
        critical_count=len(critical_stocks),
        pending_suggestions_count=len(pending),
        margin_warnings_count=len(margin_warnings),
        threshold=eff_threshold,
        critical_stocks=critical_stocks,
        pending_suggestions=pending,
        margin_warnings=margin_warnings,
        expiring_lots=expiring,
    )
