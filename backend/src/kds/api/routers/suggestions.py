"""Purchase suggestions router (G9, G10)."""

from typing import Literal

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from kds.api.deps import get_db
from kds.api.mappers import suggestion_to_out
from kds.api.schemas.suggestions import (
    EvaluateReordersOut,
    PurchaseSuggestionOut,
    SuggestionDecisionIn,
)
from kds.services import suggestions as sug_svc

router = APIRouter(prefix="/purchase-suggestions", tags=["purchase-suggestions"])


@router.get("", response_model=list[PurchaseSuggestionOut])
def list_suggestions(
    status: Literal["PENDING", "APPROVED", "RECEIVED", "REJECTED"] | None = None,
    db: Session = Depends(get_db),
) -> list[PurchaseSuggestionOut]:
    """List purchase suggestions optionally filtered by status."""
    return [suggestion_to_out(s) for s in sug_svc.list_suggestions(db, status=status)]


@router.post("/evaluate", response_model=EvaluateReordersOut)
def evaluate_all_reorders(db: Session = Depends(get_db)) -> EvaluateReordersOut:
    """Evaluate all active ingredients and create PENDING suggestions where IP <= ROP."""
    created = sug_svc.evaluate_reorders(db)
    if created:
        db.commit()
    return EvaluateReordersOut(
        created_count=len(created),
        created=[suggestion_to_out(s) for s in created],
    )


@router.get("/{suggestion_id}", response_model=PurchaseSuggestionOut)
def get_suggestion(suggestion_id: int, db: Session = Depends(get_db)) -> PurchaseSuggestionOut:
    """Get a single purchase suggestion by ID."""
    return suggestion_to_out(sug_svc.get_suggestion(db, suggestion_id))


@router.post("/{suggestion_id}/decision", response_model=PurchaseSuggestionOut)
def decide_suggestion(
    suggestion_id: int, payload: SuggestionDecisionIn, db: Session = Depends(get_db)
) -> PurchaseSuggestionOut:
    """Approve or reject a PENDING purchase suggestion."""
    sug = sug_svc.decide_suggestion(
        db,
        suggestion_id,
        decision=payload.decision,
        quantity=payload.quantity,
    )
    return suggestion_to_out(sug)
