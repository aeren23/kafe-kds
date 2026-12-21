"""Stock operations and status router (G7, G8, G9)."""

from datetime import date
from typing import Literal

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from kds.api.deps import get_db
from kds.api.mappers import lot_to_out, movement_to_out, stock_status_to_out
from kds.api.rounding import r_qty
from kds.api.schemas.sales import SuggestionBriefOut
from kds.api.schemas.stock import (
    ExpiredLotOut,
    IngredientStockStatusOut,
    StockAdjustmentIn,
    StockAdjustmentOut,
    StockExpireIn,
    StockExpireOut,
    StockLotOut,
    StockMovementOut,
    StockReceiptIn,
    UnmetDemandOut,
)
from kds.services import stock as stock_svc
from kds.services import suggestions as sug_svc

router = APIRouter(prefix="/stock", tags=["stock"])


@router.post("/receipts", response_model=StockLotOut, status_code=201)
def create_receipt(payload: StockReceiptIn, db: Session = Depends(get_db)) -> StockLotOut:
    """Record a supplier delivery lot and close matching APPROVED suggestion."""
    lot = stock_svc.receive_stock(
        db,
        ingredient_id=payload.ingredient_id,
        quantity=payload.quantity,
        received_date=payload.received_date,
        unit_price=payload.unit_price,
        purchase_suggestion_id=payload.purchase_suggestion_id,
        note=payload.note,
    )
    return lot_to_out(lot)


@router.post("/adjustments", response_model=StockAdjustmentOut, status_code=201)
def create_adjustment(
    payload: StockAdjustmentIn, db: Session = Depends(get_db)
) -> StockAdjustmentOut:
    """Record a WASTE deduction or physical COUNT adjustment."""
    mov, delta, new_suggestions = stock_svc.adjust_stock(
        db,
        ingredient_id=payload.ingredient_id,
        adj_type=payload.type,
        quantity=payload.quantity,
        counted_quantity=payload.counted_quantity,
        note=payload.note,
    )
    return StockAdjustmentOut(
        ingredient_id=payload.ingredient_id,
        type=payload.type,
        delta_quantity=r_qty(delta),
        movement=movement_to_out(mov) if mov is not None else None,
        new_suggestions=[
            SuggestionBriefOut(
                id=s.id,
                ingredient_id=s.ingredient_id,
                ingredient_code=s.ingredient.code,
                ingredient_name=s.ingredient.name,
                quantity=r_qty(float(s.quantity)),
                status=s.status.value,
                reason=s.reason,
            )
            for s in new_suggestions
        ],
    )


@router.post("/expire", response_model=StockExpireOut)
def trigger_expire(
    payload: StockExpireIn = StockExpireIn(), db: Session = Depends(get_db)
) -> StockExpireOut:
    """Manually write off lots whose expiry date has passed."""
    expired = stock_svc.expire_lots(db, as_of=payload.as_of, commit=False)
    if expired:
        sug_svc.evaluate_reorders(
            db, sorted({e.ingredient_id for e in expired}), as_of=payload.as_of
        )
        db.commit()
    return StockExpireOut(
        expired_count=len(expired),
        expired_lots=[
            ExpiredLotOut(
                lot_id=e.lot_id,
                ingredient_id=e.ingredient_id,
                ingredient_code=e.ingredient_code,
                expired_quantity=r_qty(e.expired_quantity),
                expiry_date=e.expiry_date,
            )
            for e in expired
        ],
    )


@router.get("/status", response_model=list[IngredientStockStatusOut])
def get_stock_status(
    as_of: date | None = None,
    status: Literal["CRITICAL", "REORDER", "OK"] | None = None,
    sort_by: Literal["code", "coverage_days", "status"] = "code",
    active_only: bool = False,
    db: Session = Depends(get_db),
) -> list[IngredientStockStatusOut]:
    """Return live stock levels, IP, d_bar, SS, ROP, EOQ, coverage days, and alert status."""
    rows = stock_svc.get_stock_status(
        db,
        as_of=as_of,
        status_filter=status,
        sort_by=sort_by,
        active_only=active_only,
    )
    return [stock_status_to_out(s) for s in rows]


@router.get("/lots", response_model=list[StockLotOut])
def list_lots(
    ingredient_id: int | None = None,
    only_active: bool = False,
    db: Session = Depends(get_db),
) -> list[StockLotOut]:
    """List stock lots ordered by expiry date."""
    rows = stock_svc.list_lots(db, ingredient_id=ingredient_id, only_active=only_active)
    return [lot_to_out(lot) for lot in rows]


@router.get("/movements", response_model=list[StockMovementOut])
def list_movements(
    ingredient_id: int | None = None,
    type: Literal["SALE", "RECEIPT", "WASTE", "COUNT_ADJUSTMENT", "SPOILAGE"] | None = None,
    limit: int = Query(default=200, ge=1, le=1000),
    db: Session = Depends(get_db),
) -> list[StockMovementOut]:
    """List stock movements."""
    rows = stock_svc.list_movements(
        db, ingredient_id=ingredient_id, movement_type=type, limit=limit
    )
    return [movement_to_out(m) for m in rows]


@router.get("/unmet-demands", response_model=list[UnmetDemandOut])
def list_unmet_demands(
    ingredient_id: int | None = None,
    limit: int = Query(default=200, ge=1, le=1000),
    db: Session = Depends(get_db),
) -> list[UnmetDemandOut]:
    """List unmet demand logs captured during lenient CSV sales imports."""
    rows = stock_svc.list_unmet_demands(db, ingredient_id=ingredient_id, limit=limit)
    return [
        UnmetDemandOut(
            id=r.id,
            sale_id=r.sale_id,
            ingredient_id=r.ingredient_id,
            ingredient_code=r.ingredient_code,
            ingredient_name=r.ingredient_name,
            unit=r.unit,
            quantity=r_qty(r.quantity),
            occurred_at=r.occurred_at,
        )
        for r in rows
    ]
