"""Database seeding service."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, time, timedelta

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from kds.clock import today
from kds.data.dataset import load_seed_dataset
from kds.db.models import (
    Ingredient,
    MovementType,
    PriceHistory,
    Product,
    PurchaseSuggestion,
    RecipeItem,
    Sale,
    SaleItem,
    Setting,
    StockLot,
    StockMovement,
    UnitType,
    UnmetDemand,
)


@dataclass(frozen=True, slots=True)
class SeedResult:
    """Summary of a database seed operation."""

    seeded: bool
    ingredients_count: int
    products_count: int
    recipe_items_count: int
    lots_count: int


def seed_database(
    session: Session,
    reset: bool = False,
    seed_date: date | None = None,
) -> SeedResult:
    """Load the thesis reference dataset (24 ingredients, 15 products, 65 recipe rows)."""
    if reset:
        for model in (
            UnmetDemand,
            StockMovement,
            StockLot,
            PurchaseSuggestion,
            SaleItem,
            Sale,
            PriceHistory,
            RecipeItem,
            Product,
            Ingredient,
            Setting,
        ):
            session.execute(delete(model))
        session.flush()
    else:
        existing = session.scalar(select(func.count(Ingredient.id))) or 0
        if existing > 0:
            return SeedResult(
                seeded=False,
                ingredients_count=int(existing),
                products_count=int(session.scalar(select(func.count(Product.id))) or 0),
                recipe_items_count=int(session.scalar(select(func.count(RecipeItem.id))) or 0),
                lots_count=int(session.scalar(select(func.count(StockLot.id))) or 0),
            )

    ds = load_seed_dataset()
    eff_date = seed_date or today()
    eff_dt = datetime.combine(eff_date, time(8, 0))

    p = ds.parameters
    numeric_params = {
        "service_level": p.service_level,
        "z": p.z,
        "holding_rate": p.holding_rate,
        "critical_margin": p.critical_margin,
        "abc_a": p.abc_a,
        "abc_b": p.abc_b,
        "days_per_year": float(p.days_per_year),
        "vat_rate": p.vat_rate,
        "cv": p.cv,
        "review_period_days": float(p.review_period_days),
        "ma_min_days": float(p.ma_min_days),
        "ma_max_days": float(p.ma_max_days),
    }
    for k, v in numeric_params.items():
        session.add(Setting(key=k, value=v))
    session.add(Setting(key="order_policy", value_text=p.order_policy))

    ing_map: dict[str, Ingredient] = {}
    lots_count = 0
    for spec in ds.ingredients:
        ing = Ingredient(
            code=spec.code,
            name=spec.name,
            unit=UnitType(spec.unit),
            package_size=spec.package_size,
            package_price=spec.package_price,
            waste_rate=spec.waste_rate,
            lead_time_days=spec.lead_time_days,
            order_cost=spec.order_cost,
            shelf_life_days=spec.shelf_life_days,
            active=True,
        )
        session.add(ing)
        session.flush()
        ing_map[spec.code] = ing

        if spec.initial_stock > 0:
            lot = StockLot(
                ingredient_id=ing.id,
                received_date=eff_date,
                expiry_date=eff_date + timedelta(days=spec.shelf_life_days),
                initial_quantity=spec.initial_stock,
                remaining_quantity=spec.initial_stock,
                unit_cost=spec.unit_price,
            )
            session.add(lot)
            session.flush()
            session.add(
                StockMovement(
                    ingredient_id=ing.id,
                    lot_id=lot.id,
                    type=MovementType.RECEIPT,
                    quantity=spec.initial_stock,
                    occurred_at=eff_dt,
                    note="Başlangıç stoğu (örnek veri kümesi)",
                )
            )
            lots_count += 1

    prod_map: dict[str, Product] = {}
    for pspec in ds.products:
        prod = Product(
            code=pspec.code,
            name=pspec.name,
            menu_price=pspec.menu_price,
            planned_daily_sales=pspec.planned_daily_sales,
            active=True,
        )
        session.add(prod)
        session.flush()
        prod_map[pspec.code] = prod

    for rspec in ds.recipe_items:
        session.add(
            RecipeItem(
                product_id=prod_map[rspec.product_code].id,
                ingredient_id=ing_map[rspec.ingredient_code].id,
                net_quantity=rspec.net_quantity,
            )
        )

    session.commit()
    return SeedResult(
        seeded=True,
        ingredients_count=len(ds.ingredients),
        products_count=len(ds.products),
        recipe_items_count=len(ds.recipe_items),
        lots_count=lots_count,
    )
