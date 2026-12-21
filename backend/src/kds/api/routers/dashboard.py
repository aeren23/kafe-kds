"""Dashboard router (G11)."""

from datetime import date

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from kds.api.deps import get_db
from kds.api.mappers import product_cost_to_out, stock_status_to_out, suggestion_to_out
from kds.api.rounding import r_money, r_qty, r_rate
from kds.api.schemas.dashboard import DashboardCountsOut, DashboardOut, ExpiringLotOut
from kds.services import dashboard as dash_svc

router = APIRouter(prefix="/dashboard", tags=["dashboard"])


@router.get("", response_model=DashboardOut)
def get_dashboard(
    threshold: float | None = Query(default=None, ge=0, lt=1),
    as_of: date | None = None,
    db: Session = Depends(get_db),
) -> DashboardOut:
    """Return critical stocks, pending suggestions, margin warnings, and expiring lots."""
    d = dash_svc.get_dashboard(db, threshold=threshold, as_of=as_of)
    return DashboardOut(
        as_of=d.as_of,
        threshold=r_rate(d.threshold),
        counts=DashboardCountsOut(
            critical=d.critical_count,
            reorder=d.reorder_count,
            pending_suggestions=d.pending_suggestions_count,
            margin_warnings=d.margin_warnings_count,
            today_sales_units=d.today_sales_units,
            today_revenue=r_money(d.today_revenue),
        ),
        critical_stocks=[stock_status_to_out(s) for s in d.critical_stocks],
        reorder_stocks=[stock_status_to_out(s) for s in d.reorder_stocks],
        stock_alerts=[stock_status_to_out(s) for s in d.stock_alerts],
        pending_suggestions=[suggestion_to_out(s) for s in d.pending_suggestions],
        margin_warnings=[product_cost_to_out(p) for p in d.margin_warnings],
        expiring_lots=[
            ExpiringLotOut(
                lot_id=e.lot_id,
                ingredient_id=e.ingredient_id,
                ingredient_code=e.ingredient_code,
                ingredient_name=e.ingredient_name,
                unit=e.unit,
                remaining_quantity=r_qty(e.remaining_quantity),
                expiry_date=e.expiry_date,
                days_remaining=e.days_remaining,
            )
            for e in d.expiring_lots
        ],
    )
