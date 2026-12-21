"""Dashboard aggregation service (G11)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from kds.clock import today
from kds.db.models import PurchaseSuggestion, Sale, SaleItem, StockLot, SuggestionStatus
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
    reorder_count: int
    pending_suggestions_count: int
    margin_warnings_count: int
    today_sales_units: int
    today_revenue: float
    threshold: float
    critical_stocks: list[IngredientStockStatus]
    reorder_stocks: list[IngredientStockStatus]
    stock_alerts: list[IngredientStockStatus]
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

    def _cov_key(s: IngredientStockStatus) -> tuple[float, str]:
        return (s.coverage_days if s.coverage_days is not None else 1e9, s.code)

    critical_stocks = sorted((s for s in statuses if s.status == "CRITICAL"), key=_cov_key)
    reorder_stocks = sorted((s for s in statuses if s.status == "REORDER"), key=_cov_key)
    stock_alerts = sorted(
        (s for s in statuses if s.status in {"CRITICAL", "REORDER"}), key=_cov_key
    )

    margin_warnings = [p for p in product_costs if p.below_threshold]

    day_start = datetime.combine(eff_date, datetime.min.time())
    day_end = datetime.combine(eff_date, datetime.max.time())
    today_revenue = float(
        session.scalar(
            select(func.coalesce(func.sum(Sale.total_amount), 0)).where(
                Sale.sold_at >= day_start,
                Sale.sold_at <= day_end,
            )
        )
        or 0.0
    )
    today_sales_units = int(
        session.scalar(
            select(func.coalesce(func.sum(SaleItem.quantity), 0))
            .join(Sale, Sale.id == SaleItem.sale_id)
            .where(Sale.sold_at >= day_start, Sale.sold_at <= day_end)
        )
        or 0
    )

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
            StockLot.received_date <= eff_date,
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
        reorder_count=len(reorder_stocks),
        pending_suggestions_count=len(pending),
        margin_warnings_count=len(margin_warnings),
        today_sales_units=today_sales_units,
        today_revenue=today_revenue,
        threshold=eff_threshold,
        critical_stocks=critical_stocks,
        reorder_stocks=reorder_stocks,
        stock_alerts=stock_alerts,
        pending_suggestions=pending,
        margin_warnings=margin_warnings,
        expiring_lots=expiring,
    )
