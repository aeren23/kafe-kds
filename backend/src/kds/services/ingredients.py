"""Ingredient management and price history service."""

from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from kds.api.errors import AppError
from kds.clock import now
from kds.db.models import (
    Ingredient,
    PriceHistory,
    Product,
    PurchaseSuggestion,
    RecipeItem,
    StockLot,
    StockMovement,
    UnitType,
    UnmetDemand,
)
from kds.services.costing import compute_recipe_lines_and_cost
from kds.services.settings import get_param_bundle


@dataclass(frozen=True, slots=True)
class AffectedProductImpact:
    """Cost and margin delta on a product after an ingredient price update."""

    product_id: int
    code: str
    name: str
    old_cost: float
    new_cost: float
    old_margin: float
    new_margin: float
    below_threshold: bool


def list_ingredients(session: Session, active_only: bool = False) -> list[Ingredient]:
    """List ingredients ordered by code."""
    stmt = select(Ingredient).order_by(Ingredient.code)
    if active_only:
        stmt = stmt.where(Ingredient.active.is_(True))
    return list(session.scalars(stmt).all())


def get_ingredient(session: Session, ingredient_id: int) -> Ingredient:
    """Fetch a single ingredient or raise 404."""
    ing = session.get(Ingredient, ingredient_id)
    if ing is None:
        raise AppError(404, "NOT_FOUND", f"Ham madde bulunamadı: id={ingredient_id}")
    return ing


def create_ingredient(
    session: Session,
    *,
    code: str,
    name: str,
    unit: str,
    package_size: float,
    package_price: float,
    waste_rate: float,
    lead_time_days: int,
    order_cost: float,
    shelf_life_days: int,
    active: bool = True,
) -> Ingredient:
    """Create a new ingredient."""
    existing = session.scalar(select(Ingredient).where(Ingredient.code == code))
    if existing is not None:
        raise AppError(409, "DUPLICATE_CODE", f"Bu ham madde kodu zaten var: {code}")

    ing = Ingredient(
        code=code,
        name=name,
        unit=UnitType(unit),
        package_size=package_size,
        package_price=package_price,
        waste_rate=waste_rate,
        lead_time_days=lead_time_days,
        order_cost=order_cost,
        shelf_life_days=shelf_life_days,
        active=active,
    )
    session.add(ing)
    session.commit()
    session.refresh(ing)
    return ing


def update_ingredient(
    session: Session,
    ingredient_id: int,
    updates: dict,
) -> tuple[Ingredient, list[AffectedProductImpact]]:
    """Update an ingredient, log PriceHistory on price/package change, return product impacts."""
    ing = get_ingredient(session, ingredient_id)
    params = get_param_bundle(session)

    # Snapshot affected products before updating
    affected_products = session.scalars(
        select(Product)
        .join(RecipeItem, RecipeItem.product_id == Product.id)
        .where(RecipeItem.ingredient_id == ingredient_id)
        .options(selectinload(Product.recipe_items).selectinload(RecipeItem.ingredient))
        .order_by(Product.code)
    ).all()
    before_map = {
        p.id: compute_recipe_lines_and_cost(p, params.vat_rate, params.critical_margin)[1]
        for p in affected_products
    }

    old_pkg_price = float(ing.package_price)
    old_pkg_size = float(ing.package_size)
    old_unit_price = ing.unit_price

    if "code" in updates and updates["code"] is not None and updates["code"] != ing.code:
        dup = session.scalar(select(Ingredient).where(Ingredient.code == updates["code"]))
        if dup is not None:
            raise AppError(409, "DUPLICATE_CODE", f"Bu ham madde kodu zaten var: {updates['code']}")

    for field, value in updates.items():
        if value is None:
            continue
        if field == "unit":
            setattr(ing, field, UnitType(value))
        else:
            setattr(ing, field, value)

    new_pkg_price = float(ing.package_price)
    new_pkg_size = float(ing.package_size)
    new_unit_price = ing.unit_price

    price_changed = (
        abs(old_pkg_price - new_pkg_price) > 1e-9 or abs(old_pkg_size - new_pkg_size) > 1e-9
    )
    if price_changed:
        session.add(
            PriceHistory(
                ingredient_id=ing.id,
                old_unit_price=old_unit_price,
                new_unit_price=new_unit_price,
                old_package_price=old_pkg_price,
                new_package_price=new_pkg_price,
                old_package_size=old_pkg_size,
                new_package_size=new_pkg_size,
                changed_at=now(),
            )
        )

    session.flush()

    impacts: list[AffectedProductImpact] = []
    if price_changed or "waste_rate" in updates:
        for prod in affected_products:
            session.refresh(prod)
            after = compute_recipe_lines_and_cost(prod, params.vat_rate, params.critical_margin)[1]
            before = before_map[prod.id]
            impacts.append(
                AffectedProductImpact(
                    product_id=prod.id,
                    code=prod.code,
                    name=prod.name,
                    old_cost=before.cost,
                    new_cost=after.cost,
                    old_margin=before.margin,
                    new_margin=after.margin,
                    below_threshold=after.below_threshold,
                )
            )

    session.commit()
    session.refresh(ing)
    return ing, impacts


def delete_ingredient(session: Session, ingredient_id: int) -> None:
    """Delete an ingredient if it has no dependent recipes, stock, or order records."""
    ing = get_ingredient(session, ingredient_id)
    blockers: list[str] = []
    if session.scalar(select(RecipeItem.id).where(RecipeItem.ingredient_id == ing.id).limit(1)):
        blockers.append("reçete satırı")
    if session.scalar(select(StockLot.id).where(StockLot.ingredient_id == ing.id).limit(1)):
        blockers.append("stok partisi")
    if session.scalar(
        select(StockMovement.id).where(StockMovement.ingredient_id == ing.id).limit(1)
    ):
        blockers.append("stok hareketi")
    if session.scalar(
        select(PurchaseSuggestion.id)
        .where(PurchaseSuggestion.ingredient_id == ing.id)
        .limit(1)
    ):
        blockers.append("sipariş önerisi")
    if session.scalar(
        select(UnmetDemand.id).where(UnmetDemand.ingredient_id == ing.id).limit(1)
    ):
        blockers.append("karşılanamayan talep")

    if blockers:
        refs = ", ".join(blockers)
        raise AppError(
            409,
            "INVALID_STATE",
            f"Ham madde silinemedi; ilişkili kayıtlar mevcut ({refs}). "
            "Bunun yerine active=false ile pasife alın.",
        )

    session.delete(ing)
    session.commit()


def list_all_price_history(session: Session, limit: int = 100) -> list[PriceHistory]:
    """Return recent price change history across all ingredients."""
    return list(
        session.scalars(
            select(PriceHistory)
            .options(selectinload(PriceHistory.ingredient))
            .order_by(PriceHistory.changed_at.desc(), PriceHistory.id.desc())
            .limit(limit)
        ).all()
    )


def get_price_history(session: Session, ingredient_id: int) -> list[PriceHistory]:
    """Return price change history for an ingredient."""
    get_ingredient(session, ingredient_id)
    return list(
        session.scalars(
            select(PriceHistory)
            .where(PriceHistory.ingredient_id == ingredient_id)
            .order_by(PriceHistory.changed_at.desc(), PriceHistory.id.desc())
        ).all()
    )
