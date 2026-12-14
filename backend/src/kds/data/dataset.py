"""Seed dataset loader producing pure dataclasses."""

from __future__ import annotations

import csv
import json
from dataclasses import dataclass
from pathlib import Path

DATA_DIR = Path(__file__).resolve().parent


@dataclass(frozen=True, slots=True)
class IngredientSpec:
    """Seed specification for a raw ingredient."""

    code: str
    name: str
    unit: str
    package_size: float
    package_price: float
    waste_rate: float
    lead_time_days: int
    order_cost: float
    shelf_life_days: int
    initial_stock: float

    @property
    def unit_price(self) -> float:
        """Unit price derived from package price and size."""
        return self.package_price / self.package_size


@dataclass(frozen=True, slots=True)
class ProductSpec:
    """Seed specification for a menu product."""

    code: str
    name: str
    menu_price: float
    planned_daily_sales: float


@dataclass(frozen=True, slots=True)
class RecipeItemSpec:
    """Seed specification for a recipe line item."""

    product_code: str
    ingredient_code: str
    net_quantity: float


@dataclass(frozen=True, slots=True)
class ParametersSpec:
    """Global model parameters."""

    service_level: float
    z: float
    holding_rate: float
    critical_margin: float
    abc_a: float
    abc_b: float
    days_per_year: int
    vat_rate: float
    cv: float
    review_period_days: int
    ma_min_days: int
    ma_max_days: int
    order_policy: str


@dataclass(frozen=True, slots=True)
class SeedDataset:
    """Complete immutable seed dataset."""

    ingredients: list[IngredientSpec]
    products: list[ProductSpec]
    recipe_items: list[RecipeItemSpec]
    parameters: ParametersSpec


def load_seed_dataset(data_dir: Path = DATA_DIR) -> SeedDataset:
    """Load ingredients, products, recipes, and parameters from disk."""
    with (data_dir / "ingredients.csv").open(newline="", encoding="utf-8") as f:
        ingredients = [
            IngredientSpec(
                code=r["code"],
                name=r["name"],
                unit=r["unit"],
                package_size=float(r["package_size"]),
                package_price=float(r["package_price"]),
                waste_rate=float(r["waste_rate"]),
                lead_time_days=int(r["lead_time_days"]),
                order_cost=float(r["order_cost"]),
                shelf_life_days=int(r["shelf_life_days"]),
                initial_stock=float(r["initial_stock"]),
            )
            for r in csv.DictReader(f)
        ]

    with (data_dir / "products.csv").open(newline="", encoding="utf-8") as f:
        products = [
            ProductSpec(
                code=r["code"],
                name=r["name"],
                menu_price=float(r["menu_price"]),
                planned_daily_sales=float(r["planned_daily_sales"]),
            )
            for r in csv.DictReader(f)
        ]

    with (data_dir / "recipe_items.csv").open(newline="", encoding="utf-8") as f:
        recipe_items = [
            RecipeItemSpec(
                product_code=r["product_code"],
                ingredient_code=r["ingredient_code"],
                net_quantity=float(r["net_quantity"]),
            )
            for r in csv.DictReader(f)
        ]

    with (data_dir / "parameters.json").open(encoding="utf-8") as f:
        p = json.load(f)
        parameters = ParametersSpec(
            service_level=float(p["service_level"]),
            z=float(p["z"]),
            holding_rate=float(p["holding_rate"]),
            critical_margin=float(p["critical_margin"]),
            abc_a=float(p["abc_a"]),
            abc_b=float(p["abc_b"]),
            days_per_year=int(p["days_per_year"]),
            vat_rate=float(p["vat_rate"]),
            cv=float(p["cv"]),
            review_period_days=int(p["review_period_days"]),
            ma_min_days=int(p["ma_min_days"]),
            ma_max_days=int(p["ma_max_days"]),
            order_policy=str(p["order_policy"]),
        )

    return SeedDataset(
        ingredients=ingredients,
        products=products,
        recipe_items=recipe_items,
        parameters=parameters,
    )
