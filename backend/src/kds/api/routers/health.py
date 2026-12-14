"""Health check router."""

from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.orm import Session

from kds.api.deps import get_db
from kds.api.schemas.common import HealthOut

router = APIRouter(tags=["health"])


@router.get("/health", response_model=HealthOut)
def health_check(db: Session = Depends(get_db)) -> HealthOut:
    """Verify API and database connectivity."""
    db.execute(text("SELECT 1"))
    return HealthOut(status="ok", database="ok")
