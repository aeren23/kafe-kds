"""Admin router (gated by ALLOW_ADMIN)."""

from datetime import date

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy.orm import Session

from kds.api.deps import get_db
from kds.api.errors import AppError
from kds.config import get_settings
from kds.services.seeding import seed_database

router = APIRouter(prefix="/admin", tags=["admin"])


class SeedRequest(BaseModel):
    reset: bool = True
    seed_date: date | None = None


class SeedResponse(BaseModel):
    seeded: bool
    ingredients_count: int
    products_count: int
    recipe_items_count: int
    lots_count: int


@router.post("/seed", response_model=SeedResponse)
def admin_seed(
    payload: SeedRequest = SeedRequest(),
    db: Session = Depends(get_db),
) -> SeedResponse:
    """Seed or reset the database with the thesis dataset."""
    if not get_settings().allow_admin:
        raise AppError(403, "FORBIDDEN", "Admin uç noktaları devre dışı.")
    res = seed_database(db, reset=payload.reset, seed_date=payload.seed_date)
    return SeedResponse(
        seeded=res.seeded,
        ingredients_count=res.ingredients_count,
        products_count=res.products_count,
        recipe_items_count=res.recipe_items_count,
        lots_count=res.lots_count,
    )
