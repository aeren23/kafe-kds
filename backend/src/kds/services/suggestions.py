"""Purchase suggestion generation and decision workflow service."""

from __future__ import annotations

from datetime import date, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from kds.api.errors import AppError
from kds.clock import now, today
from kds.core.formulas import eoq, eoq_capped, inventory_position, rop, safety_stock
from kds.core.policies import select_order_quantity
from kds.db.models import Ingredient, PurchaseSuggestion, SuggestionStatus
from kds.services.demand import estimate_daily_demands
from kds.services.settings import get_param_bundle
from kds.services.stock import get_on_hand_map, get_on_order_map


def evaluate_reorders(
    session: Session,
    ingredient_ids: list[int] | None = None,
    as_of: date | None = None,
) -> list[PurchaseSuggestion]:
    """Create PENDING purchase suggestions where IP <= ROP and no open suggestion exists."""
    eff_date = as_of or today()
    params = get_param_bundle(session)

    stmt = select(Ingredient).where(Ingredient.active.is_(True)).order_by(Ingredient.code)
    if ingredient_ids is not None:
        if not ingredient_ids:
            return []
        stmt = stmt.where(Ingredient.id.in_(ingredient_ids))
    ingredients = session.scalars(stmt).all()
    if not ingredients:
        return []

    ing_ids = [i.id for i in ingredients]
    open_ids = set(
        session.scalars(
            select(PurchaseSuggestion.ingredient_id).where(
                PurchaseSuggestion.ingredient_id.in_(ing_ids),
                PurchaseSuggestion.status.in_(
                    [SuggestionStatus.PENDING, SuggestionStatus.APPROVED]
                ),
            )
        ).all()
    )

    candidate_ids = [i.id for i in ingredients if i.id not in open_ids]
    if not candidate_ids:
        return []

    demands = estimate_daily_demands(session, candidate_ids, as_of=eff_date)
    on_hand_map = get_on_hand_map(session, eff_date, candidate_ids)
    on_order_map = get_on_order_map(session, candidate_ids)

    created: list[PurchaseSuggestion] = []
    ts = now()
    for ing in ingredients:
        if ing.id not in candidate_ids:
            continue
        est = demands[ing.id]
        if est.d_bar <= 0.0:
            continue
        on_hand = on_hand_map.get(ing.id, 0.0)
        on_order = on_order_map.get(ing.id, 0.0)
        ip = inventory_position(on_hand, on_order)
        ss = safety_stock(params.z, est.sigma, ing.lead_time_days)
        rop_val = rop(est.d_bar, ing.lead_time_days, ss)

        if ip <= rop_val:
            q_star = eoq(
                est.d_bar,
                float(ing.order_cost),
                params.holding_rate,
                ing.unit_price,
                params.days_per_year,
            )
            q_cap, is_capped = eoq_capped(q_star, est.d_bar, ing.shelf_life_days)
            qty, reason = select_order_quantity(q_star, q_cap, is_capped, params.order_policy)
            if qty <= 0.0:
                continue

            sug = PurchaseSuggestion(
                ingredient_id=ing.id,
                quantity=qty,
                status=SuggestionStatus.PENDING,
                reason=reason,
                rop_at_creation=rop_val,
                ip_at_creation=ip,
                created_at=ts,
            )
            session.add(sug)
            created.append(sug)

    if created:
        session.flush()
    return created


def list_suggestions(
    session: Session,
    status: str | None = None,
) -> list[PurchaseSuggestion]:
    """List purchase suggestions optionally filtered by status."""
    stmt = (
        select(PurchaseSuggestion)
        .options(selectinload(PurchaseSuggestion.ingredient))
        .order_by(PurchaseSuggestion.created_at.desc(), PurchaseSuggestion.id.desc())
    )
    if status is not None:
        try:
            st_enum = SuggestionStatus(status)
        except ValueError as exc:
            allowed = ", ".join(s.value for s in SuggestionStatus)
            raise AppError(
                422,
                "VALIDATION",
                f"Geçersiz öneri durumu: {status}. Geçerli seçenekler: {allowed}.",
            ) from exc
        stmt = stmt.where(PurchaseSuggestion.status == st_enum)
    return list(session.scalars(stmt).all())


def get_suggestion(session: Session, suggestion_id: int) -> PurchaseSuggestion:
    """Fetch a single purchase suggestion by ID or raise 404."""
    sug = session.scalar(
        select(PurchaseSuggestion)
        .where(PurchaseSuggestion.id == suggestion_id)
        .options(selectinload(PurchaseSuggestion.ingredient))
    )
    if sug is None:
        raise AppError(404, "NOT_FOUND", f"Sipariş önerisi bulunamadı: id={suggestion_id}")
    return sug


def decide_suggestion(
    session: Session,
    suggestion_id: int,
    *,
    decision: str,
    quantity: float | None = None,
) -> PurchaseSuggestion:
    """Approve or reject a PENDING purchase suggestion."""
    sug = session.scalar(
        select(PurchaseSuggestion)
        .where(PurchaseSuggestion.id == suggestion_id)
        .options(selectinload(PurchaseSuggestion.ingredient))
    )
    if sug is None:
        raise AppError(404, "NOT_FOUND", f"Sipariş önerisi bulunamadı: id={suggestion_id}")
    if sug.status != SuggestionStatus.PENDING:
        raise AppError(
            409,
            "INVALID_STATE",
            f"Yalnızca PENDING öneriler karara bağlanabilir (mevcut: {sug.status.value}).",
        )

    decided_ts = now()
    if decision == "approve":
        if quantity is not None:
            if quantity <= 0:
                raise AppError(422, "VALIDATION", "Sipariş miktarı > 0 olmalıdır.")
            sug.quantity = quantity
        sug.status = SuggestionStatus.APPROVED
        sug.decided_at = decided_ts
        sug.expected_delivery = decided_ts.date() + timedelta(
            days=sug.ingredient.lead_time_days
        )
    elif decision == "reject":
        sug.status = SuggestionStatus.REJECTED
        sug.decided_at = decided_ts
    else:
        raise AppError(422, "VALIDATION", f"Geçersiz karar: {decision}")

    session.commit()
    session.refresh(sug)
    return sug
