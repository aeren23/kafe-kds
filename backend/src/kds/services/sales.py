"""Transactional sale recording and FIFO stock deduction service (G6, G9)."""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from datetime import date, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from kds.api.errors import AppError
from kds.clock import now
from kds.core.formulas import gross_qty
from kds.db.models import (
    Ingredient,
    MovementType,
    Product,
    PurchaseSuggestion,
    RecipeItem,
    Sale,
    SaleItem,
    SaleSource,
)
from kds.services.costing import compute_recipe_lines_and_cost
from kds.services.settings import get_param_bundle
from kds.services.stock import (
    consume_fifo,
    expire_lots,
    get_on_hand_map,
    get_stock_status,
)
from kds.services.suggestions import evaluate_reorders


@dataclass(frozen=True, slots=True)
class DeductionSummary:
    """Total deducted quantity for one ingredient in a sale."""

    ingredient_id: int
    ingredient_code: str
    ingredient_name: str
    unit: str
    quantity: float


@dataclass(frozen=True, slots=True)
class SaleResult:
    """Full result of a recorded sale transaction."""

    sale: Sale
    deductions: list[DeductionSummary]
    new_suggestions: list[PurchaseSuggestion]
    warnings: list[str]


def create_sale(
    session: Session,
    items: list[tuple[int | None, str | None, int]],
    sold_at: datetime | None = None,
    source: SaleSource = SaleSource.API,
) -> SaleResult:
    """Record a sale and deduct gross ingredient quantities FIFO in a single transaction."""
    if not items:
        raise AppError(422, "VALIDATION", "Satış en az bir ürün kalemi içermelidir.")

    params = get_param_bundle(session)
    eff_dt = sold_at or now()
    eff_date = eff_dt.date()

    # Load and validate all requested products
    products_by_id: dict[int, Product] = {}
    products_by_code: dict[str, Product] = {}
    req_ids = {pid for pid, _pc, _q in items if pid is not None}
    req_codes = {pc for _pid, pc, _q in items if pc is not None}

    if req_ids:
        for p in session.scalars(
            select(Product)
            .where(Product.id.in_(req_ids))
            .options(selectinload(Product.recipe_items).selectinload(RecipeItem.ingredient))
        ).all():
            products_by_id[p.id] = p
            products_by_code[p.code] = p

    if req_codes:
        for p in session.scalars(
            select(Product)
            .where(Product.code.in_(req_codes))
            .options(selectinload(Product.recipe_items).selectinload(RecipeItem.ingredient))
        ).all():
            products_by_id[p.id] = p
            products_by_code[p.code] = p

    resolved_items: list[tuple[Product, int]] = []
    for pid, pcode, qty in items:
        if qty <= 0:
            raise AppError(422, "VALIDATION", "Satış adedi > 0 olmalıdır.")
        prod = (
            products_by_id.get(pid)
            if pid is not None
            else (products_by_code.get(pcode) if pcode is not None else None)
        )
        if prod is None:
            ident = f"id={pid}" if pid is not None else f"code={pcode}"
            raise AppError(404, "NOT_FOUND", f"Ürün bulunamadı: {ident}")
        if not prod.active:
            raise AppError(422, "VALIDATION", f"Pasif ürün satılamaz: {prod.code}")
        if not prod.recipe_items:
            raise AppError(
                422,
                "PRODUCT_HAS_NO_RECIPE",
                f"Reçetesi tanımlanmamış ürün satılamaz: {prod.code} ({prod.name})",
            )
        resolved_items.append((prod, qty))

    # Aggregate gross ingredient requirements
    required_by_ing: dict[int, float] = defaultdict(float)
    total_amount = 0.0
    item_costs: dict[int, float] = {}

    for prod, qty in resolved_items:
        total_amount += float(prod.menu_price) * qty
        if prod.id not in item_costs:
            _, cost_sum = compute_recipe_lines_and_cost(
                prod, params.vat_rate, params.critical_margin
            )
            item_costs[prod.id] = cost_sum.cost
        for r in prod.recipe_items:
            b_ij = gross_qty(float(r.net_quantity), float(r.ingredient.waste_rate))
            required_by_ing[r.ingredient_id] += b_ij * qty

    locked_ids = sorted(required_by_ing.keys())
    # Lock ingredients in deterministic ID order to avoid deadlocks under concurrency
    locked_ings = session.scalars(
        select(Ingredient)
        .where(Ingredient.id.in_(locked_ids))
        .order_by(Ingredient.id.asc())
        .with_for_update()
    ).all()
    ing_map = {i.id: i for i in locked_ings}

    # Expire overdue lots before checking availability
    expire_lots(session, as_of=eff_date, occurred_at=eff_dt, commit=False)

    on_hand_map = get_on_hand_map(session, eff_date, locked_ids)
    insufficient = []
    for ing_id in locked_ids:
        req_q = required_by_ing[ing_id]
        avail_q = on_hand_map.get(ing_id, 0.0)
        if avail_q + 1e-9 < req_q:
            ing = ing_map[ing_id]
            insufficient.append(
                {
                    "ingredient_code": ing.code,
                    "ingredient_name": ing.name,
                    "required": round(req_q, 2),
                    "available": round(avail_q, 2),
                }
            )

    if insufficient:
        session.rollback()
        raise AppError(
            409,
            "INSUFFICIENT_STOCK",
            "Yetersiz stok nedeniyle satış kaydedilemedi; işlem geri alındı.",
            items=insufficient,
        )

    sale = Sale(sold_at=eff_dt, total_amount=total_amount, source=source)
    session.add(sale)
    session.flush()

    for prod, qty in resolved_items:
        session.add(
            SaleItem(
                sale_id=sale.id,
                product_id=prod.id,
                quantity=qty,
                unit_price=float(prod.menu_price),
                unit_cost=item_costs[prod.id],
            )
        )

    deductions: list[DeductionSummary] = []
    for ing_id in locked_ids:
        req_q = required_by_ing[ing_id]
        consume_fifo(
            session,
            ingredient_id=ing_id,
            required_qty=req_q,
            as_of=eff_date,
            occurred_at=eff_dt,
            movement_type=MovementType.SALE,
            sale_id=sale.id,
            note=f"Satış #{sale.id}",
            lenient=False,
        )
        ing = ing_map[ing_id]
        deductions.append(
            DeductionSummary(
                ingredient_id=ing.id,
                ingredient_code=ing.code,
                ingredient_name=ing.name,
                unit=ing.unit.value,
                quantity=req_q,
            )
        )

    session.flush()
    new_suggestions = evaluate_reorders(session, locked_ids, as_of=eff_date)
    session.commit()
    session.refresh(sale)

    # Build concise status warnings for touched ingredients
    status_by_id = {
        s.ingredient_id: s
        for s in get_stock_status(session, as_of=eff_date)
        if s.ingredient_id in ing_map
    }
    warnings: list[str] = []
    for ing_id in locked_ids:
        st = status_by_id.get(ing_id)
        if st and st.status in {"CRITICAL", "REORDER"}:
            label = "Kritik stok" if st.status == "CRITICAL" else "Sipariş noktası (ROP)"
            warnings.append(f"{st.name} ({st.code}): {label}")

    return SaleResult(
        sale=sale,
        deductions=sorted(deductions, key=lambda d: d.ingredient_code),
        new_suggestions=new_suggestions,
        warnings=warnings,
    )


def list_sales(
    session: Session,
    date_from: date | None = None,
    date_to: date | None = None,
    limit: int = 200,
) -> list[Sale]:
    """List sales filtered by optional date range."""
    stmt = (
        select(Sale)
        .options(selectinload(Sale.items).selectinload(SaleItem.product))
        .order_by(Sale.sold_at.desc(), Sale.id.desc())
        .limit(limit)
    )
    if date_from is not None:
        stmt = stmt.where(Sale.sold_at >= datetime.combine(date_from, datetime.min.time()))
    if date_to is not None:
        stmt = stmt.where(Sale.sold_at <= datetime.combine(date_to, datetime.max.time()))
    return list(session.scalars(stmt).all())


def get_sale(session: Session, sale_id: int) -> Sale:
    """Fetch a single sale with items and product metadata, or raise 404."""
    sale = session.scalar(
        select(Sale)
        .where(Sale.id == sale_id)
        .options(selectinload(Sale.items).selectinload(SaleItem.product))
    )
    if sale is None:
        raise AppError(404, "NOT_FOUND", f"Satış bulunamadı: id={sale_id}")
    return sale
