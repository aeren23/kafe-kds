"""CSV sales import service (lenient mode recording UnmetDemand, G12)."""

from __future__ import annotations

import csv
import io
from collections import defaultdict
from dataclasses import dataclass
from datetime import date, datetime, time

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from kds.api.errors import AppError
from kds.core.formulas import gross_qty
from kds.db.models import (
    MovementType,
    Product,
    RecipeItem,
    Sale,
    SaleItem,
    SaleSource,
    UnmetDemand,
)
from kds.services.costing import compute_recipe_lines_and_cost
from kds.services.settings import get_param_bundle
from kds.services.stock import consume_fifo, expire_lots
from kds.services.suggestions import evaluate_reorders


@dataclass(frozen=True, slots=True)
class ImportSalesResult:
    """Summary of a lenient CSV sales import."""

    rows_processed: int
    sales_created: int
    total_units_sold: int
    unmet_records_count: int
    unmet_by_ingredient: dict[str, float]


def import_sales_csv(session: Session, raw_bytes: bytes) -> ImportSalesResult:
    """Import historical/synthetic sales from CSV (date, product_code, quantity).

    Processes rows chronologically by (date, product_code). Deducts stock FIFO
    in lenient mode and records shortfalls in UnmetDemand.
    """
    try:
        text_content = raw_bytes.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise AppError(422, "VALIDATION", "CSV dosyası UTF-8 kodlamalı olmalıdır.") from exc

    reader = csv.DictReader(io.StringIO(text_content))
    if not reader.fieldnames:
        raise AppError(422, "VALIDATION", "CSV başlık satırı bulunamadı.")

    headers = {h.strip() for h in reader.fieldnames if h}
    required = {"date", "product_code", "quantity"}
    if not required.issubset(headers):
        missing = sorted(required - headers)
        raise AppError(
            422,
            "VALIDATION",
            f"CSV dosyasında zorunlu sütunlar eksik: {missing}",
        )

    grouped: dict[tuple[date, str], int] = defaultdict(int)
    rows_processed = 0
    for idx, row in enumerate(reader, start=2):
        raw_date = (row.get("date") or "").strip()
        raw_code = (row.get("product_code") or "").strip()
        raw_qty = (row.get("quantity") or "").strip()
        if not raw_date and not raw_code and not raw_qty:
            continue
        try:
            d_val = date.fromisoformat(raw_date)
        except ValueError as exc:
            raise AppError(
                422, "VALIDATION", f"Satır {idx}: geçersiz tarih formatı '{raw_date}'."
            ) from exc
        try:
            q_val = int(float(raw_qty))
        except ValueError as exc:
            raise AppError(
                422, "VALIDATION", f"Satır {idx}: geçersiz adet '{raw_qty}'."
            ) from exc
        if q_val < 0:
            raise AppError(422, "VALIDATION", f"Satır {idx}: adet negatif olamaz.")
        rows_processed += 1
        if q_val > 0:
            grouped[(d_val, raw_code)] += q_val

    if not grouped:
        return ImportSalesResult(
            rows_processed=rows_processed,
            sales_created=0,
            total_units_sold=0,
            unmet_records_count=0,
            unmet_by_ingredient={},
        )

    codes = sorted({code for _d, code in grouped})
    products = session.scalars(
        select(Product)
        .where(Product.code.in_(codes))
        .options(selectinload(Product.recipe_items).selectinload(RecipeItem.ingredient))
    ).all()
    prod_map = {p.code: p for p in products}
    missing_codes = sorted(set(codes) - set(prod_map.keys()))
    if missing_codes:
        raise AppError(404, "NOT_FOUND", f"Bilinmeyen ürün kodları: {missing_codes}")

    params = get_param_bundle(session)
    cost_cache: dict[str, float] = {}
    for code, prod in prod_map.items():
        if not prod.recipe_items:
            raise AppError(
                422,
                "PRODUCT_HAS_NO_RECIPE",
                f"Reçetesi tanımlanmamış ürün içe aktarılamaz: {code}",
            )
        _, summary = compute_recipe_lines_and_cost(
            prod, params.vat_rate, params.critical_margin
        )
        cost_cache[code] = summary.cost

    sorted_keys = sorted(grouped.keys(), key=lambda x: (x[0], x[1]))
    current_day: date | None = None
    sales_created = 0
    total_units = 0
    unmet_count = 0
    unmet_by_ing: dict[str, float] = defaultdict(float)

    for sale_day, prod_code in sorted_keys:
        qty = grouped[(sale_day, prod_code)]
        if sale_day != current_day:
            current_day = sale_day
            expire_lots(
                session,
                as_of=sale_day,
                occurred_at=datetime.combine(sale_day, time(8, 0)),
                commit=False,
            )

        prod = prod_map[prod_code]
        sale_dt = datetime.combine(sale_day, time(12, 0))
        sale = Sale(
            sold_at=sale_dt,
            total_amount=float(prod.menu_price) * qty,
            source=SaleSource.IMPORT,
        )
        session.add(sale)
        session.flush()
        session.add(
            SaleItem(
                sale_id=sale.id,
                product_id=prod.id,
                quantity=qty,
                unit_price=float(prod.menu_price),
                unit_cost=cost_cache[prod_code],
            )
        )
        sales_created += 1
        total_units += qty

        for item in sorted(prod.recipe_items, key=lambda r: r.ingredient.code):
            ing = item.ingredient
            req_q = gross_qty(float(item.net_quantity), float(ing.waste_rate)) * qty
            _deducted, unmet = consume_fifo(
                session,
                ingredient_id=ing.id,
                required_qty=req_q,
                as_of=sale_day,
                occurred_at=sale_dt,
                movement_type=MovementType.SALE,
                sale_id=sale.id,
                note=f"CSV İçe Aktarım #{sale.id}",
                lenient=True,
            )
            if unmet > 1e-9:
                session.add(
                    UnmetDemand(
                        sale_id=sale.id,
                        ingredient_id=ing.id,
                        quantity=unmet,
                        occurred_at=sale_dt,
                    )
                )
                unmet_count += 1
                unmet_by_ing[ing.code] += unmet

    last_day = sorted_keys[-1][0]
    evaluate_reorders(session, as_of=last_day)
    session.commit()

    return ImportSalesResult(
        rows_processed=rows_processed,
        sales_created=sales_created,
        total_units_sold=total_units,
        unmet_records_count=unmet_count,
        unmet_by_ingredient={k: round(v, 2) for k, v in sorted(unmet_by_ing.items())},
    )
