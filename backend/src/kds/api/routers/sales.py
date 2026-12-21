"""Sales router (G6, G9)."""

from datetime import date

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from kds.api.deps import get_db
from kds.api.rounding import r_money, r_qty
from kds.api.schemas.sales import (
    DeductionOut,
    SaleCreateIn,
    SaleItemDetailOut,
    SaleOut,
    SaleResultOut,
    SuggestionBriefOut,
)
from kds.db.models import Sale
from kds.services import sales as sales_svc

router = APIRouter(prefix="/sales", tags=["sales"])


def _sale_to_out(s: Sale) -> SaleOut:
    return SaleOut(
        id=s.id,
        sold_at=s.sold_at,
        total_amount=r_money(float(s.total_amount)),
        source=s.source.value,
        items=[
            SaleItemDetailOut(
                product_id=it.product_id,
                product_code=it.product.code,
                product_name=it.product.name,
                quantity=it.quantity,
                unit_price=r_money(float(it.unit_price)),
                unit_cost=r_money(float(it.unit_cost)),
            )
            for it in s.items
        ],
    )


@router.post("", response_model=SaleResultOut, status_code=201)
def create_sale(payload: SaleCreateIn, db: Session = Depends(get_db)) -> SaleResultOut:
    """Record a sale, deduct FIFO recipe ingredients, and create reorder suggestions."""
    res = sales_svc.create_sale(
        db,
        items=[(i.product_id, i.product_code, i.quantity) for i in payload.items],
        sold_at=payload.sold_at,
    )
    return SaleResultOut(
        sale_id=res.sale.id,
        sold_at=res.sale.sold_at,
        total_amount=r_money(float(res.sale.total_amount)),
        deductions=[
            DeductionOut(
                ingredient_id=d.ingredient_id,
                ingredient_code=d.ingredient_code,
                ingredient_name=d.ingredient_name,
                unit=d.unit,
                quantity=r_qty(d.quantity),
            )
            for d in res.deductions
        ],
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
            for s in res.new_suggestions
        ],
        warnings=res.warnings,
    )


@router.get("", response_model=list[SaleOut])
def list_sales(
    date_from: date | None = Query(default=None, alias="from"),
    date_to: date | None = Query(default=None, alias="to"),
    limit: int = Query(default=200, ge=1, le=1000),
    db: Session = Depends(get_db),
) -> list[SaleOut]:
    """List sales with line items."""
    rows = sales_svc.list_sales(db, date_from=date_from, date_to=date_to, limit=limit)
    return [_sale_to_out(s) for s in rows]


@router.get("/{sale_id}", response_model=SaleOut)
def get_sale(sale_id: int, db: Session = Depends(get_db)) -> SaleOut:
    """Get a single sale with line items."""
    return _sale_to_out(sales_svc.get_sale(db, sale_id))
