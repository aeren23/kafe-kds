"""Shared Pydantic response mappers with consistent rounding."""

from __future__ import annotations

from kds.api.rounding import r_money, r_qty, r_rate, r_unit_price
from kds.api.schemas.products import ProductCostOut
from kds.api.schemas.stock import IngredientStockStatusOut, StockLotOut, StockMovementOut
from kds.api.schemas.suggestions import PurchaseSuggestionOut
from kds.db.models import PurchaseSuggestion, StockLot, StockMovement
from kds.services.costing import ProductCostSummary
from kds.services.stock import IngredientStockStatus


def stock_status_to_out(s: IngredientStockStatus) -> IngredientStockStatusOut:
    """Convert IngredientStockStatus dataclass to API schema."""
    return IngredientStockStatusOut(
        ingredient_id=s.ingredient_id,
        code=s.code,
        name=s.name,
        unit=s.unit,
        on_hand=r_qty(s.on_hand),
        on_order=r_qty(s.on_order),
        ip=r_qty(s.ip),
        d_bar=r_qty(s.d_bar),
        d_bar_source=s.d_bar_source,
        sigma=r_qty(s.sigma),
        ss=r_qty(s.ss),
        rop=r_qty(s.rop),
        eoq=r_qty(s.eoq),
        eoq_capped=r_qty(s.eoq_capped),
        capped=s.capped,
        coverage_days=r_qty(s.coverage_days) if s.coverage_days is not None else None,
        status=s.status,
        nearest_expiry=s.nearest_expiry,
        lead_time_days=s.lead_time_days,
        shelf_life_days=s.shelf_life_days,
        unit_price=r_unit_price(s.unit_price),
        active=s.active,
    )


def suggestion_to_out(s: PurchaseSuggestion) -> PurchaseSuggestionOut:
    """Convert PurchaseSuggestion ORM row to API schema."""
    return PurchaseSuggestionOut(
        id=s.id,
        ingredient_id=s.ingredient_id,
        ingredient_code=s.ingredient.code,
        ingredient_name=s.ingredient.name,
        unit=s.ingredient.unit.value,
        quantity=r_qty(float(s.quantity)),
        status=s.status.value,
        reason=s.reason,
        rop_at_creation=r_qty(float(s.rop_at_creation)),
        ip_at_creation=r_qty(float(s.ip_at_creation)),
        created_at=s.created_at,
        decided_at=s.decided_at,
        expected_delivery=s.expected_delivery,
        received_at=s.received_at,
    )


def lot_to_out(lot: StockLot) -> StockLotOut:
    """Convert StockLot ORM row to API schema."""
    return StockLotOut(
        id=lot.id,
        ingredient_id=lot.ingredient_id,
        ingredient_code=lot.ingredient.code,
        ingredient_name=lot.ingredient.name,
        unit=lot.ingredient.unit.value,
        received_date=lot.received_date,
        expiry_date=lot.expiry_date,
        initial_quantity=r_qty(float(lot.initial_quantity)),
        remaining_quantity=r_qty(float(lot.remaining_quantity)),
        unit_cost=r_unit_price(float(lot.unit_cost)),
        purchase_suggestion_id=lot.purchase_suggestion_id,
    )


def movement_to_out(m: StockMovement) -> StockMovementOut:
    """Convert StockMovement ORM row to API schema."""
    return StockMovementOut(
        id=m.id,
        ingredient_id=m.ingredient_id,
        ingredient_code=m.ingredient.code,
        ingredient_name=m.ingredient.name,
        lot_id=m.lot_id,
        sale_id=m.sale_id,
        type=m.type.value,
        quantity=r_qty(float(m.quantity)),
        occurred_at=m.occurred_at,
        note=m.note,
    )


def product_cost_to_out(s: ProductCostSummary) -> ProductCostOut:
    """Convert ProductCostSummary dataclass to API schema."""
    return ProductCostOut(
        id=s.id,
        code=s.code,
        name=s.name,
        menu_price=r_money(s.menu_price),
        net_price=r_money(s.net_price),
        cost=r_money(s.cost),
        margin=r_rate(s.margin),
        below_threshold=s.below_threshold,
        has_recipe=s.has_recipe,
        active=s.active,
    )
