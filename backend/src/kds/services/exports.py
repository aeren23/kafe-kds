"""CSV dataset export service (G12)."""

from __future__ import annotations

import csv
import io

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from kds.api.errors import AppError
from kds.db.models import (
    Ingredient,
    PriceHistory,
    PurchaseSuggestion,
    Sale,
    SaleItem,
    StockMovement,
    UnmetDemand,
)
from kds.services.analysis import get_abc_analysis
from kds.services.costing import list_product_costs
from kds.services.stock import get_stock_status


def _to_csv(headers: list[str], rows: list[list[object]]) -> str:
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(headers)
    writer.writerows(rows)
    return buf.getvalue()


def export_dataset_csv(session: Session, dataset: str) -> tuple[str, str]:
    """Export requested dataset as (filename, csv_content)."""
    if dataset == "stock-status":
        items = get_stock_status(session)
        rows = [
            [
                s.code,
                s.name,
                s.unit,
                round(s.on_hand, 2),
                round(s.on_order, 2),
                round(s.ip, 2),
                round(s.d_bar, 2),
                s.d_bar_source,
                round(s.sigma, 2),
                round(s.ss, 2),
                round(s.rop, 2),
                round(s.eoq, 2),
                round(s.eoq_capped, 2),
                s.capped,
                round(s.coverage_days, 2) if s.coverage_days is not None else "",
                s.status,
                s.nearest_expiry.isoformat() if s.nearest_expiry else "",
            ]
            for s in items
        ]
        headers = [
            "code",
            "name",
            "unit",
            "on_hand",
            "on_order",
            "ip",
            "d_bar",
            "d_bar_source",
            "sigma",
            "ss",
            "rop",
            "eoq",
            "eoq_capped",
            "capped",
            "coverage_days",
            "status",
            "nearest_expiry",
        ]
        return "stock_status.csv", _to_csv(headers, rows)

    if dataset == "product-costs":
        _threshold, items = list_product_costs(session)
        rows = [
            [
                p.code,
                p.name,
                round(p.menu_price, 2),
                round(p.net_price, 2),
                round(p.cost, 2),
                round(p.margin, 4),
                p.below_threshold,
                p.has_recipe,
                p.active,
            ]
            for p in items
        ]
        headers = [
            "code",
            "name",
            "menu_price",
            "net_price",
            "cost",
            "margin",
            "below_threshold",
            "has_recipe",
            "active",
        ]
        return "product_costs.csv", _to_csv(headers, rows)

    if dataset == "abc":
        summary = get_abc_analysis(session)
        rows = [
            [
                i.rank,
                i.code,
                i.name,
                i.unit,
                round(i.d_bar, 2),
                round(i.annual_demand, 2),
                round(i.unit_price, 6),
                round(i.annual_value, 2),
                round(i.share, 4),
                round(i.previous_cumulative_share, 4),
                round(i.cumulative_share, 4),
                i.abc_class,
            ]
            for i in summary.items
        ]
        headers = [
            "rank",
            "code",
            "name",
            "unit",
            "d_bar",
            "annual_demand",
            "unit_price",
            "annual_value",
            "share",
            "previous_cumulative_share",
            "cumulative_share",
            "abc_class",
        ]
        return "abc_analysis.csv", _to_csv(headers, rows)

    if dataset == "movements":
        movs = session.scalars(
            select(StockMovement)
            .join(Ingredient, Ingredient.id == StockMovement.ingredient_id)
            .options(selectinload(StockMovement.ingredient))
            .order_by(StockMovement.occurred_at.desc(), StockMovement.id.desc())
        ).all()
        rows = [
            [
                m.id,
                m.ingredient.code,
                m.ingredient.name,
                m.lot_id or "",
                m.sale_id or "",
                m.type.value,
                round(float(m.quantity), 2),
                m.occurred_at.isoformat(),
                m.note or "",
            ]
            for m in movs
        ]
        headers = [
            "id",
            "ingredient_code",
            "ingredient_name",
            "lot_id",
            "sale_id",
            "type",
            "quantity",
            "occurred_at",
            "note",
        ]
        return "stock_movements.csv", _to_csv(headers, rows)

    if dataset == "sales":
        sales = session.scalars(
            select(Sale)
            .options(selectinload(Sale.items).selectinload(SaleItem.product))
            .order_by(Sale.sold_at.desc(), Sale.id.desc())
        ).all()
        rows = []
        for s in sales:
            for it in s.items:
                rows.append(
                    [
                        s.id,
                        s.sold_at.isoformat(),
                        s.source.value,
                        it.product.code,
                        it.product.name,
                        it.quantity,
                        round(float(it.unit_price), 2),
                        round(float(it.unit_cost), 2),
                        round(float(s.total_amount), 2),
                    ]
                )
        headers = [
            "sale_id",
            "sold_at",
            "source",
            "product_code",
            "product_name",
            "quantity",
            "unit_price",
            "unit_cost",
            "sale_total",
        ]
        return "sales.csv", _to_csv(headers, rows)

    if dataset == "suggestions":
        sugs = session.scalars(
            select(PurchaseSuggestion)
            .options(selectinload(PurchaseSuggestion.ingredient))
            .order_by(PurchaseSuggestion.created_at.desc(), PurchaseSuggestion.id.desc())
        ).all()
        rows = [
            [
                s.id,
                s.ingredient.code,
                s.ingredient.name,
                round(float(s.quantity), 2),
                s.status.value,
                s.reason,
                round(float(s.rop_at_creation), 2),
                round(float(s.ip_at_creation), 2),
                s.created_at.isoformat(),
                s.decided_at.isoformat() if s.decided_at else "",
                s.expected_delivery.isoformat() if s.expected_delivery else "",
                s.received_at.isoformat() if s.received_at else "",
            ]
            for s in sugs
        ]
        headers = [
            "id",
            "ingredient_code",
            "ingredient_name",
            "quantity",
            "status",
            "reason",
            "rop_at_creation",
            "ip_at_creation",
            "created_at",
            "decided_at",
            "expected_delivery",
            "received_at",
        ]
        return "purchase_suggestions.csv", _to_csv(headers, rows)

    if dataset == "unmet-demands":
        unmet_rows = session.execute(
            select(UnmetDemand, Ingredient)
            .join(Ingredient, Ingredient.id == UnmetDemand.ingredient_id)
            .order_by(UnmetDemand.occurred_at.desc(), UnmetDemand.id.desc())
        ).all()
        rows = [
            [
                u.id,
                u.sale_id,
                ing.code,
                ing.name,
                ing.unit.value,
                round(float(u.quantity), 2),
                u.occurred_at.isoformat(),
            ]
            for u, ing in unmet_rows
        ]
        headers = [
            "id",
            "sale_id",
            "ingredient_code",
            "ingredient_name",
            "unit",
            "quantity",
            "occurred_at",
        ]
        return "unmet_demands.csv", _to_csv(headers, rows)

    if dataset == "price-history":
        ph_rows = session.scalars(
            select(PriceHistory)
            .options(selectinload(PriceHistory.ingredient))
            .order_by(PriceHistory.changed_at.desc(), PriceHistory.id.desc())
        ).all()
        rows = [
            [
                p.id,
                p.ingredient.code,
                p.ingredient.name,
                round(float(p.old_package_price), 2),
                round(float(p.new_package_price), 2),
                round(float(p.old_package_size), 2),
                round(float(p.new_package_size), 2),
                round(float(p.old_unit_price), 6),
                round(float(p.new_unit_price), 6),
                p.changed_at.isoformat(),
            ]
            for p in ph_rows
        ]
        headers = [
            "id",
            "ingredient_code",
            "ingredient_name",
            "old_package_price",
            "new_package_price",
            "old_package_size",
            "new_package_size",
            "old_unit_price",
            "new_unit_price",
            "changed_at",
        ]
        return "price_history.csv", _to_csv(headers, rows)

    raise AppError(
        422,
        "VALIDATION",
        f"Geçersiz dışa aktarım veri kümesi: {dataset}. "
        "Geçerli seçenekler: stock-status, product-costs, abc, movements, "
        "sales, suggestions, unmet-demands, price-history.",
    )
