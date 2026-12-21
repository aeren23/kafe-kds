"""Stock lot, FIFO deduction, expiry spoilage, receipt, and adjustment service."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, time, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from kds.api.errors import AppError
from kds.clock import now, today
from kds.core.formulas import (
    coverage_days,
    eoq,
    eoq_capped,
    inventory_position,
    rop,
    safety_stock,
)
from kds.core.policies import determine_stock_status
from kds.db.models import (
    Ingredient,
    MovementType,
    PurchaseSuggestion,
    StockLot,
    StockMovement,
    SuggestionStatus,
    UnmetDemand,
)
from kds.services.demand import estimate_daily_demands
from kds.services.settings import get_param_bundle


@dataclass(frozen=True, slots=True)
class ExpiredLotRecord:
    """Record of an expired lot written off as spoilage."""

    lot_id: int
    ingredient_id: int
    ingredient_code: str
    expired_quantity: float
    expiry_date: date


@dataclass(frozen=True, slots=True)
class IngredientStockStatus:
    """Computed stock metrics and alert status for one ingredient."""

    ingredient_id: int
    code: str
    name: str
    unit: str
    on_hand: float
    on_order: float
    ip: float
    d_bar: float
    d_bar_source: str
    sigma: float
    ss: float
    rop: float
    eoq: float
    eoq_capped: float
    capped: bool
    coverage_days: float | None
    status: str
    nearest_expiry: date | None
    lead_time_days: int
    shelf_life_days: int
    unit_price: float
    active: bool


def expire_lots(
    session: Session,
    as_of: date | None = None,
    occurred_at: datetime | None = None,
    commit: bool = False,
) -> list[ExpiredLotRecord]:
    """Write off any lot with expiry_date <= as_of and remaining_quantity > 0 as SPOILAGE."""
    eff_date = as_of or today()
    eff_dt = occurred_at or now()

    lots = session.scalars(
        select(StockLot)
        .options(selectinload(StockLot.ingredient))
        .where(StockLot.expiry_date <= eff_date, StockLot.remaining_quantity > 0)
        .order_by(StockLot.expiry_date.asc(), StockLot.id.asc())
    ).all()

    records: list[ExpiredLotRecord] = []
    for lot in lots:
        rem = float(lot.remaining_quantity)
        if rem <= 1e-9:
            continue
        lot.remaining_quantity = 0.0
        session.add(
            StockMovement(
                ingredient_id=lot.ingredient_id,
                lot_id=lot.id,
                type=MovementType.SPOILAGE,
                quantity=-rem,
                occurred_at=eff_dt,
                note=f"SKT doldu (SKT: {lot.expiry_date.isoformat()})",
            )
        )
        records.append(
            ExpiredLotRecord(
                lot_id=lot.id,
                ingredient_id=lot.ingredient_id,
                ingredient_code=lot.ingredient.code,
                expired_quantity=rem,
                expiry_date=lot.expiry_date,
            )
        )

    if records:
        session.flush()
    if commit and records:
        session.commit()
    return records


def get_on_hand_map(
    session: Session,
    as_of: date,
    ingredient_ids: list[int] | None = None,
) -> dict[int, float]:
    """Sum usable remaining stock (received_date <= as_of < expiry_date) per ingredient."""
    stmt = (
        select(
            StockLot.ingredient_id,
            func.coalesce(func.sum(StockLot.remaining_quantity), 0),
        )
        .where(
            StockLot.received_date <= as_of,
            StockLot.expiry_date > as_of,
            StockLot.remaining_quantity > 0,
        )
        .group_by(StockLot.ingredient_id)
    )
    if ingredient_ids is not None:
        stmt = stmt.where(StockLot.ingredient_id.in_(ingredient_ids))
    return {int(r[0]): float(r[1]) for r in session.execute(stmt).all()}


def get_on_order_map(
    session: Session,
    ingredient_ids: list[int] | None = None,
) -> dict[int, float]:
    """Sum APPROVED (in-transit) suggestion quantities per ingredient."""
    stmt = (
        select(
            PurchaseSuggestion.ingredient_id,
            func.coalesce(func.sum(PurchaseSuggestion.quantity), 0),
        )
        .where(PurchaseSuggestion.status == SuggestionStatus.APPROVED)
        .group_by(PurchaseSuggestion.ingredient_id)
    )
    if ingredient_ids is not None:
        stmt = stmt.where(PurchaseSuggestion.ingredient_id.in_(ingredient_ids))
    return {int(r[0]): float(r[1]) for r in session.execute(stmt).all()}


def consume_fifo(
    session: Session,
    *,
    ingredient_id: int,
    required_qty: float,
    as_of: date,
    occurred_at: datetime,
    movement_type: MovementType,
    sale_id: int | None = None,
    note: str | None = None,
    lenient: bool = False,
) -> tuple[float, float]:
    """Deduct quantity FIFO from usable lots. Returns (deducted_qty, unmet_qty)."""
    lots = session.scalars(
        select(StockLot)
        .where(
            StockLot.ingredient_id == ingredient_id,
            StockLot.received_date <= as_of,
            StockLot.expiry_date > as_of,
            StockLot.remaining_quantity > 0,
        )
        .order_by(StockLot.received_date.asc(), StockLot.id.asc())
    ).all()

    remaining_need = float(required_qty)
    deducted = 0.0

    for lot in lots:
        if remaining_need <= 1e-9:
            break
        avail = float(lot.remaining_quantity)
        take = min(avail, remaining_need)
        if take <= 1e-9:
            continue
        lot.remaining_quantity = max(0.0, avail - take)
        deducted += take
        remaining_need -= take
        session.add(
            StockMovement(
                ingredient_id=ingredient_id,
                lot_id=lot.id,
                sale_id=sale_id,
                type=movement_type,
                quantity=-take,
                occurred_at=occurred_at,
                note=note,
            )
        )

    unmet = max(0.0, remaining_need)
    if unmet <= 1e-9:
        unmet = 0.0
    if not lenient and unmet > 0.0:
        raise ValueError(f"FIFO insufficient for ingredient {ingredient_id}: unmet={unmet}")
    return deducted, unmet


def receive_stock(
    session: Session,
    *,
    ingredient_id: int,
    quantity: float,
    received_date: date | None = None,
    unit_price: float | None = None,
    purchase_suggestion_id: int | None = None,
    note: str | None = None,
) -> StockLot:
    """Record a supplier receipt as a new stock lot and close matching APPROVED suggestion."""
    ing = session.get(Ingredient, ingredient_id)
    if ing is None:
        raise AppError(404, "NOT_FOUND", f"Ham madde bulunamadı: id={ingredient_id}")

    today_date = today()
    eff_date = received_date or today_date
    eff_dt = now() if received_date is None else datetime.combine(eff_date, time(9, 0))
    expire_as_of = min(eff_date, today_date)
    expire_dt = now() if eff_date > today_date else eff_dt
    expire_lots(session, as_of=expire_as_of, occurred_at=expire_dt, commit=False)

    linked_suggestion: PurchaseSuggestion | None = None
    if purchase_suggestion_id is not None:
        linked_suggestion = session.get(PurchaseSuggestion, purchase_suggestion_id)
        if linked_suggestion is None:
            raise AppError(
                404, "NOT_FOUND", f"Sipariş önerisi bulunamadı: id={purchase_suggestion_id}"
            )
        if linked_suggestion.ingredient_id != ingredient_id:
            raise AppError(
                409,
                "INVALID_STATE",
                "Sipariş önerisi seçilen ham maddeye ait değil.",
            )
        if linked_suggestion.status != SuggestionStatus.APPROVED:
            cur_st = linked_suggestion.status.value
            raise AppError(
                409,
                "INVALID_STATE",
                f"Yalnızca APPROVED öneriler teslim alınabilir (mevcut: {cur_st}).",
            )
    else:
        linked_suggestion = session.scalar(
            select(PurchaseSuggestion).where(
                PurchaseSuggestion.ingredient_id == ingredient_id,
                PurchaseSuggestion.status == SuggestionStatus.APPROVED,
            )
        )

    eff_unit_cost = unit_price if unit_price is not None else ing.unit_price
    lot = StockLot(
        ingredient_id=ing.id,
        received_date=eff_date,
        expiry_date=eff_date + timedelta(days=ing.shelf_life_days),
        initial_quantity=quantity,
        remaining_quantity=quantity,
        unit_cost=eff_unit_cost,
        purchase_suggestion_id=linked_suggestion.id if linked_suggestion else None,
    )
    session.add(lot)
    session.flush()

    session.add(
        StockMovement(
            ingredient_id=ing.id,
            lot_id=lot.id,
            type=MovementType.RECEIPT,
            quantity=quantity,
            occurred_at=eff_dt,
            note=note or "Mal kabul",
        )
    )

    if linked_suggestion is not None:
        linked_suggestion.status = SuggestionStatus.RECEIVED
        linked_suggestion.received_at = eff_dt

    session.commit()
    session.refresh(lot)
    return lot


def adjust_stock(
    session: Session,
    *,
    ingredient_id: int,
    adj_type: str,
    quantity: float | None = None,
    counted_quantity: float | None = None,
    note: str | None = None,
) -> tuple[StockMovement | None, float, list[PurchaseSuggestion]]:
    """Record WASTE or COUNT adjustment; returns (movement, delta_quantity, new_suggestions)."""
    from kds.services.suggestions import evaluate_reorders

    ing = session.get(Ingredient, ingredient_id)
    if ing is None:
        raise AppError(404, "NOT_FOUND", f"Ham madde bulunamadı: id={ingredient_id}")

    eff_dt = now()
    eff_date = eff_dt.date()
    expire_lots(session, as_of=eff_date, occurred_at=eff_dt, commit=False)

    on_hand = get_on_hand_map(session, eff_date, [ing.id]).get(ing.id, 0.0)
    new_suggestions: list[PurchaseSuggestion] = []

    if adj_type == "WASTE":
        if quantity is None or quantity <= 0:
            raise AppError(422, "VALIDATION", "WASTE işlemi için quantity > 0 olmalıdır.")
        if on_hand + 1e-9 < quantity:
            session.rollback()
            raise AppError(
                409,
                "INSUFFICIENT_STOCK",
                "Fire düşümü için yeterli stok yok.",
                items=[
                    {
                        "ingredient_code": ing.code,
                        "ingredient_name": ing.name,
                        "required": round(quantity, 2),
                        "available": round(on_hand, 2),
                    }
                ],
            )
        consume_fifo(
            session,
            ingredient_id=ing.id,
            required_qty=quantity,
            as_of=eff_date,
            occurred_at=eff_dt,
            movement_type=MovementType.WASTE,
            note=note or "Fire kaydı",
            lenient=False,
        )
        new_suggestions = evaluate_reorders(session, [ing.id], as_of=eff_date)
        session.commit()
        for sug in new_suggestions:
            session.refresh(sug)
        mov = session.scalar(
            select(StockMovement)
            .where(StockMovement.ingredient_id == ing.id)
            .order_by(StockMovement.id.desc())
        )
        return mov, -float(quantity), new_suggestions

    if adj_type == "COUNT":
        if counted_quantity is None or counted_quantity < 0:
            raise AppError(422, "VALIDATION", "COUNT işlemi için counted_quantity >= 0 olmalıdır.")
        diff = float(counted_quantity) - on_hand
        if diff < -1e-6:
            consume_fifo(
                session,
                ingredient_id=ing.id,
                required_qty=-diff,
                as_of=eff_date,
                occurred_at=eff_dt,
                movement_type=MovementType.COUNT_ADJUSTMENT,
                note=note or "Sayım düzeltmesi (azaltma)",
                lenient=False,
            )
            new_suggestions = evaluate_reorders(session, [ing.id], as_of=eff_date)
        elif diff > 1e-6:
            lot = StockLot(
                ingredient_id=ing.id,
                received_date=eff_date,
                expiry_date=eff_date + timedelta(days=ing.shelf_life_days),
                initial_quantity=diff,
                remaining_quantity=diff,
                unit_cost=ing.unit_price,
            )
            session.add(lot)
            session.flush()
            session.add(
                StockMovement(
                    ingredient_id=ing.id,
                    lot_id=lot.id,
                    type=MovementType.COUNT_ADJUSTMENT,
                    quantity=diff,
                    occurred_at=eff_dt,
                    note=note or "Sayım düzeltmesi (artırma)",
                )
            )
        else:
            session.add(
                StockMovement(
                    ingredient_id=ing.id,
                    lot_id=None,
                    type=MovementType.COUNT_ADJUSTMENT,
                    quantity=0.0,
                    occurred_at=eff_dt,
                    note=note or "Sayım doğrulaması (fark yok)",
                )
            )
        session.commit()
        for sug in new_suggestions:
            session.refresh(sug)
        mov = session.scalar(
            select(StockMovement)
            .where(StockMovement.ingredient_id == ing.id)
            .order_by(StockMovement.id.desc())
        )
        return mov, diff, new_suggestions

    raise AppError(422, "VALIDATION", f"Geçersiz düzeltme türü: {adj_type}")


def get_stock_status(
    session: Session,
    as_of: date | None = None,
    *,
    status_filter: str | None = None,
    sort_by: str = "code",
    active_only: bool = False,
) -> list[IngredientStockStatus]:
    """Compute stock status (on_hand, IP, d_bar, SS, ROP, EOQ, K, status) for all ingredients."""
    from kds.services.suggestions import evaluate_reorders

    eff_date = as_of or today()
    expired = expire_lots(session, as_of=eff_date, commit=False)
    if expired:
        evaluate_reorders(session, sorted({e.ingredient_id for e in expired}), as_of=eff_date)
        session.commit()

    params = get_param_bundle(session)
    stmt = select(Ingredient).order_by(Ingredient.code)
    if active_only:
        stmt = stmt.where(Ingredient.active.is_(True))
    ingredients = session.scalars(stmt).all()
    if not ingredients:
        return []

    ing_ids = [i.id for i in ingredients]
    demands = estimate_daily_demands(session, ing_ids, as_of=eff_date)
    on_hand_map = get_on_hand_map(session, eff_date, ing_ids)
    on_order_map = get_on_order_map(session, ing_ids)

    nearest_rows = session.execute(
        select(StockLot.ingredient_id, func.min(StockLot.expiry_date))
        .where(
            StockLot.ingredient_id.in_(ing_ids),
            StockLot.received_date <= eff_date,
            StockLot.expiry_date > eff_date,
            StockLot.remaining_quantity > 0,
        )
        .group_by(StockLot.ingredient_id)
    ).all()
    nearest_map = {int(r[0]): r[1] for r in nearest_rows}

    statuses: list[IngredientStockStatus] = []
    for ing in ingredients:
        est = demands[ing.id]
        on_hand = on_hand_map.get(ing.id, 0.0)
        on_order = on_order_map.get(ing.id, 0.0)
        ip = inventory_position(on_hand, on_order)
        ss = safety_stock(params.z, est.sigma, ing.lead_time_days)
        rop_val = rop(est.d_bar, ing.lead_time_days, ss)
        q_star = eoq(
            est.d_bar,
            float(ing.order_cost),
            params.holding_rate,
            ing.unit_price,
            params.days_per_year,
        )
        q_cap, is_capped = eoq_capped(q_star, est.d_bar, ing.shelf_life_days)
        cov = coverage_days(on_hand, est.d_bar)
        status = determine_stock_status(on_hand, ip, est.d_bar, ing.lead_time_days, rop_val)

        if status_filter is not None and status != status_filter:
            continue

        statuses.append(
            IngredientStockStatus(
                ingredient_id=ing.id,
                code=ing.code,
                name=ing.name,
                unit=ing.unit.value,
                on_hand=on_hand,
                on_order=on_order,
                ip=ip,
                d_bar=est.d_bar,
                d_bar_source=est.source,
                sigma=est.sigma,
                ss=ss,
                rop=rop_val,
                eoq=q_star,
                eoq_capped=q_cap,
                capped=is_capped,
                coverage_days=cov,
                status=status,
                nearest_expiry=nearest_map.get(ing.id),
                lead_time_days=ing.lead_time_days,
                shelf_life_days=ing.shelf_life_days,
                unit_price=ing.unit_price,
                active=ing.active,
            )
        )

    if sort_by == "coverage_days":
        statuses.sort(
            key=lambda s: (s.coverage_days if s.coverage_days is not None else 1e9, s.code)
        )
    elif sort_by == "status":
        rank = {"CRITICAL": 0, "REORDER": 1, "OK": 2}
        statuses.sort(
            key=lambda s: (
                rank.get(s.status, 3),
                s.coverage_days if s.coverage_days is not None else 1e9,
                s.code,
            )
        )
    elif sort_by != "code":
        raise AppError(
            422,
            "VALIDATION",
            f"Geçersiz sort_by değeri: {sort_by}. Geçerli: code, coverage_days, status.",
        )

    return statuses


def list_lots(
    session: Session,
    ingredient_id: int | None = None,
    only_active: bool = False,
) -> list[StockLot]:
    """List stock lots ordered by expiry date."""
    stmt = (
        select(StockLot)
        .options(selectinload(StockLot.ingredient))
        .order_by(StockLot.expiry_date.asc(), StockLot.id.asc())
    )
    if ingredient_id is not None:
        stmt = stmt.where(StockLot.ingredient_id == ingredient_id)
    if only_active:
        stmt = stmt.where(StockLot.remaining_quantity > 0)
    return list(session.scalars(stmt).all())


def list_movements(
    session: Session,
    ingredient_id: int | None = None,
    movement_type: str | None = None,
    limit: int = 200,
) -> list[StockMovement]:
    """List recent stock movements."""
    stmt = (
        select(StockMovement)
        .options(selectinload(StockMovement.ingredient))
        .order_by(StockMovement.occurred_at.desc(), StockMovement.id.desc())
    )
    if ingredient_id is not None:
        stmt = stmt.where(StockMovement.ingredient_id == ingredient_id)
    if movement_type is not None:
        try:
            mv_enum = MovementType(movement_type)
        except ValueError as exc:
            allowed = ", ".join(m.value for m in MovementType)
            raise AppError(
                422,
                "VALIDATION",
                f"Geçersiz hareket türü: {movement_type}. Geçerli seçenekler: {allowed}.",
            ) from exc
        stmt = stmt.where(StockMovement.type == mv_enum)
    stmt = stmt.limit(limit)
    return list(session.scalars(stmt).all())


@dataclass(frozen=True, slots=True)
class UnmetDemandRecord:
    """Unmet demand row enriched with ingredient metadata."""

    id: int
    sale_id: int
    ingredient_id: int
    ingredient_code: str
    ingredient_name: str
    unit: str
    quantity: float
    occurred_at: datetime


def list_unmet_demands(
    session: Session,
    ingredient_id: int | None = None,
    limit: int = 200,
) -> list[UnmetDemandRecord]:
    """List unmet demand logs recorded during lenient CSV imports."""
    stmt = (
        select(UnmetDemand, Ingredient)
        .join(Ingredient, Ingredient.id == UnmetDemand.ingredient_id)
        .order_by(UnmetDemand.occurred_at.desc(), UnmetDemand.id.desc())
        .limit(limit)
    )
    if ingredient_id is not None:
        stmt = stmt.where(UnmetDemand.ingredient_id == ingredient_id)
    rows = session.execute(stmt).all()
    return [
        UnmetDemandRecord(
            id=u.id,
            sale_id=u.sale_id,
            ingredient_id=u.ingredient_id,
            ingredient_code=ing.code,
            ingredient_name=ing.name,
            unit=ing.unit.value,
            quantity=float(u.quantity),
            occurred_at=u.occurred_at,
        )
        for u, ing in rows
    ]
