"""Database ORM models (portable across PostgreSQL and SQLite)."""

from __future__ import annotations

import enum
from datetime import date, datetime

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    Enum,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from kds.clock import now
from kds.db.base import Base


class UnitType(enum.StrEnum):
    ML = "ml"
    G = "g"
    SET = "set"


class SaleSource(enum.StrEnum):
    API = "api"
    IMPORT = "import"


class MovementType(enum.StrEnum):
    SALE = "SALE"
    RECEIPT = "RECEIPT"
    WASTE = "WASTE"
    COUNT_ADJUSTMENT = "COUNT_ADJUSTMENT"
    SPOILAGE = "SPOILAGE"


class SuggestionStatus(enum.StrEnum):
    PENDING = "PENDING"
    APPROVED = "APPROVED"
    RECEIVED = "RECEIVED"
    REJECTED = "REJECTED"


class Ingredient(Base):
    __tablename__ = "ingredients"
    __table_args__ = (
        CheckConstraint("package_size > 0", name="ck_ingredients_package_size_pos"),
        CheckConstraint("package_price >= 0", name="ck_ingredients_package_price_nonneg"),
        CheckConstraint("waste_rate >= 0 AND waste_rate < 1", name="ck_ingredients_waste_rate"),
        CheckConstraint("lead_time_days >= 0", name="ck_ingredients_lead_time_nonneg"),
        CheckConstraint("order_cost >= 0", name="ck_ingredients_order_cost_nonneg"),
        CheckConstraint("shelf_life_days >= 1", name="ck_ingredients_shelf_life_pos"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    code: Mapped[str] = mapped_column(String(32), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    unit: Mapped[UnitType] = mapped_column(
        Enum(UnitType, native_enum=False, values_callable=lambda e: [x.value for x in e]),
        nullable=False,
    )
    package_size: Mapped[float] = mapped_column(Numeric(18, 6), nullable=False)
    package_price: Mapped[float] = mapped_column(Numeric(12, 2), nullable=False)
    waste_rate: Mapped[float] = mapped_column(Numeric(6, 4), nullable=False)
    lead_time_days: Mapped[int] = mapped_column(Integer, nullable=False)
    order_cost: Mapped[float] = mapped_column(Numeric(12, 2), nullable=False)
    shelf_life_days: Mapped[int] = mapped_column(Integer, nullable=False)
    active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=now)

    recipe_items: Mapped[list[RecipeItem]] = relationship(back_populates="ingredient")
    price_history: Mapped[list[PriceHistory]] = relationship(
        back_populates="ingredient", order_by="PriceHistory.changed_at.desc()"
    )
    stock_lots: Mapped[list[StockLot]] = relationship(back_populates="ingredient")

    @property
    def unit_price(self) -> float:
        """Unit price derived from package_price / package_size."""
        return float(self.package_price) / float(self.package_size)


class Product(Base):
    __tablename__ = "products"
    __table_args__ = (
        CheckConstraint("menu_price >= 0", name="ck_products_menu_price_nonneg"),
        CheckConstraint("planned_daily_sales >= 0", name="ck_products_planned_sales_nonneg"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    code: Mapped[str] = mapped_column(String(32), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    menu_price: Mapped[float] = mapped_column(Numeric(12, 2), nullable=False)
    planned_daily_sales: Mapped[float] = mapped_column(Numeric(12, 4), nullable=False, default=0)
    active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    recipe_items: Mapped[list[RecipeItem]] = relationship(
        back_populates="product", cascade="all, delete-orphan"
    )


class RecipeItem(Base):
    __tablename__ = "recipe_items"
    __table_args__ = (
        UniqueConstraint("product_id", "ingredient_id", name="uq_recipe_product_ingredient"),
        CheckConstraint("net_quantity > 0", name="ck_recipe_net_quantity_pos"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    product_id: Mapped[int] = mapped_column(
        ForeignKey("products.id", ondelete="CASCADE"), nullable=False, index=True
    )
    ingredient_id: Mapped[int] = mapped_column(
        ForeignKey("ingredients.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    net_quantity: Mapped[float] = mapped_column(Numeric(18, 6), nullable=False)

    product: Mapped[Product] = relationship(back_populates="recipe_items")
    ingredient: Mapped[Ingredient] = relationship(back_populates="recipe_items")


class PriceHistory(Base):
    __tablename__ = "price_history"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    ingredient_id: Mapped[int] = mapped_column(
        ForeignKey("ingredients.id", ondelete="CASCADE"), nullable=False, index=True
    )
    old_unit_price: Mapped[float] = mapped_column(Numeric(18, 8), nullable=False)
    new_unit_price: Mapped[float] = mapped_column(Numeric(18, 8), nullable=False)
    old_package_price: Mapped[float] = mapped_column(Numeric(12, 2), nullable=False)
    new_package_price: Mapped[float] = mapped_column(Numeric(12, 2), nullable=False)
    old_package_size: Mapped[float] = mapped_column(Numeric(18, 6), nullable=False)
    new_package_size: Mapped[float] = mapped_column(Numeric(18, 6), nullable=False)
    changed_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=now)

    ingredient: Mapped[Ingredient] = relationship(back_populates="price_history")


class Setting(Base):
    __tablename__ = "settings"

    key: Mapped[str] = mapped_column(String(64), primary_key=True)
    value: Mapped[float | None] = mapped_column(Numeric(18, 6), nullable=True)
    value_text: Mapped[str | None] = mapped_column(String(64), nullable=True)


class Sale(Base):
    __tablename__ = "sales"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    sold_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=now, index=True)
    total_amount: Mapped[float] = mapped_column(Numeric(12, 2), nullable=False)
    source: Mapped[SaleSource] = mapped_column(
        Enum(SaleSource, native_enum=False, values_callable=lambda e: [x.value for x in e]),
        nullable=False,
        default=SaleSource.API,
    )

    items: Mapped[list[SaleItem]] = relationship(
        back_populates="sale", cascade="all, delete-orphan"
    )


class SaleItem(Base):
    __tablename__ = "sale_items"
    __table_args__ = (CheckConstraint("quantity > 0", name="ck_sale_items_quantity_pos"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    sale_id: Mapped[int] = mapped_column(
        ForeignKey("sales.id", ondelete="CASCADE"), nullable=False, index=True
    )
    product_id: Mapped[int] = mapped_column(
        ForeignKey("products.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    unit_price: Mapped[float] = mapped_column(Numeric(12, 2), nullable=False)
    unit_cost: Mapped[float] = mapped_column(Numeric(12, 2), nullable=False)

    sale: Mapped[Sale] = relationship(back_populates="items")
    product: Mapped[Product] = relationship()


class PurchaseSuggestion(Base):
    __tablename__ = "purchase_suggestions"
    __table_args__ = (
        CheckConstraint("quantity > 0", name="ck_purchase_suggestions_qty_pos"),
        Index(
            "ix_purchase_suggestions_open_ingredient",
            "ingredient_id",
            unique=True,
            sqlite_where=text("status IN ('PENDING', 'APPROVED')"),
            postgresql_where=text("status IN ('PENDING', 'APPROVED')"),
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    ingredient_id: Mapped[int] = mapped_column(
        ForeignKey("ingredients.id", ondelete="CASCADE"), nullable=False, index=True
    )
    quantity: Mapped[float] = mapped_column(Numeric(18, 6), nullable=False)
    status: Mapped[SuggestionStatus] = mapped_column(
        Enum(SuggestionStatus, native_enum=False, values_callable=lambda e: [x.value for x in e]),
        nullable=False,
        default=SuggestionStatus.PENDING,
        index=True,
    )
    reason: Mapped[str] = mapped_column(String(255), nullable=False)
    rop_at_creation: Mapped[float] = mapped_column(Numeric(18, 6), nullable=False)
    ip_at_creation: Mapped[float] = mapped_column(Numeric(18, 6), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=now)
    decided_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    expected_delivery: Mapped[date | None] = mapped_column(Date, nullable=True)
    received_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    ingredient: Mapped[Ingredient] = relationship()


class StockLot(Base):
    __tablename__ = "stock_lots"
    __table_args__ = (
        CheckConstraint("initial_quantity >= 0", name="ck_stock_lots_initial_nonneg"),
        CheckConstraint("remaining_quantity >= 0", name="ck_stock_lots_remaining_nonneg"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    ingredient_id: Mapped[int] = mapped_column(
        ForeignKey("ingredients.id", ondelete="CASCADE"), nullable=False, index=True
    )
    received_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    expiry_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    initial_quantity: Mapped[float] = mapped_column(Numeric(18, 6), nullable=False)
    remaining_quantity: Mapped[float] = mapped_column(Numeric(18, 6), nullable=False)
    unit_cost: Mapped[float] = mapped_column(Numeric(18, 8), nullable=False)
    purchase_suggestion_id: Mapped[int | None] = mapped_column(
        ForeignKey("purchase_suggestions.id", ondelete="SET NULL"), nullable=True
    )

    ingredient: Mapped[Ingredient] = relationship(back_populates="stock_lots")


class StockMovement(Base):
    __tablename__ = "stock_movements"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    ingredient_id: Mapped[int] = mapped_column(
        ForeignKey("ingredients.id", ondelete="CASCADE"), nullable=False, index=True
    )
    lot_id: Mapped[int | None] = mapped_column(
        ForeignKey("stock_lots.id", ondelete="SET NULL"), nullable=True, index=True
    )
    sale_id: Mapped[int | None] = mapped_column(
        ForeignKey("sales.id", ondelete="SET NULL"), nullable=True, index=True
    )
    type: Mapped[MovementType] = mapped_column(
        Enum(MovementType, native_enum=False, values_callable=lambda e: [x.value for x in e]),
        nullable=False,
        index=True,
    )
    quantity: Mapped[float] = mapped_column(Numeric(18, 6), nullable=False)
    occurred_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=now, index=True)
    note: Mapped[str | None] = mapped_column(Text, nullable=True)

    ingredient: Mapped[Ingredient] = relationship()


class UnmetDemand(Base):
    __tablename__ = "unmet_demands"
    __table_args__ = (CheckConstraint("quantity > 0", name="ck_unmet_demands_quantity_pos"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    sale_id: Mapped[int] = mapped_column(
        ForeignKey("sales.id", ondelete="CASCADE"), nullable=False, index=True
    )
    ingredient_id: Mapped[int] = mapped_column(
        ForeignKey("ingredients.id", ondelete="CASCADE"), nullable=False, index=True
    )
    quantity: Mapped[float] = mapped_column(Numeric(18, 6), nullable=False)
    occurred_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=now, index=True)
