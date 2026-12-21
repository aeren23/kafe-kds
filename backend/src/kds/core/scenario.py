"""Read-only price-increase what-if scenario calculations (Eq 2.12, Section 2.3.4)."""

from __future__ import annotations

from dataclasses import dataclass

from kds.core.formulas import breakeven_increase, margin, net_price, product_cost


@dataclass(frozen=True, slots=True)
class ScenarioRecipeLine:
    """Single recipe line with gross quantity and current unit price."""

    ingredient_code: str
    gross_quantity: float
    unit_price: float


@dataclass(frozen=True, slots=True)
class ScenarioProductInput:
    """Product snapshot for scenario analysis."""

    code: str
    name: str
    menu_price: float
    lines: list[ScenarioRecipeLine]


@dataclass(frozen=True, slots=True)
class ScenarioProductResult:
    """Before/after cost and margin result for one product."""

    code: str
    name: str
    affected: bool
    current_cost: float
    new_cost: float
    net_sale_price: float
    current_margin: float
    new_margin: float
    change_pp: float
    below_threshold: bool
    breakeven_increases: dict[str, float | None]


@dataclass(frozen=True, slots=True)
class ScenarioSummary:
    """Complete scenario output."""

    results: list[ScenarioProductResult]
    affected_count: int
    below_count: int


def run_price_scenario(
    products: list[ScenarioProductInput],
    changes: dict[str, float],
    vat_rate: float,
    critical_margin: float,
) -> ScenarioSummary:
    """Simulate ingredient price percentage changes without modifying any stored state."""
    results: list[ScenarioProductResult] = []
    affected_count = 0
    below_count = 0

    for prod in products:
        p_net = net_price(prod.menu_price, vat_rate)
        curr_cost = product_cost((ln.gross_quantity, ln.unit_price) for ln in prod.lines)
        new_cost = product_cost(
            (ln.gross_quantity, ln.unit_price * (1.0 + changes.get(ln.ingredient_code, 0.0)))
            for ln in prod.lines
        )
        curr_margin = margin(p_net, curr_cost)
        new_margin = margin(p_net, new_cost)
        affected = any(
            ln.ingredient_code in changes and changes[ln.ingredient_code] != 0.0
            for ln in prod.lines
        )
        below = bool(prod.lines) and (new_margin < critical_margin)

        breakevens: dict[str, float | None] = {}
        for ln in prod.lines:
            if ln.ingredient_code in changes:
                breakevens[ln.ingredient_code] = breakeven_increase(
                    net_sale_price=p_net,
                    cost=curr_cost,
                    gross_qty_val=ln.gross_quantity,
                    unit_price=ln.unit_price,
                    critical_margin=critical_margin,
                )

        if affected:
            affected_count += 1
            if below:
                below_count += 1

        results.append(
            ScenarioProductResult(
                code=prod.code,
                name=prod.name,
                affected=affected,
                current_cost=curr_cost,
                new_cost=new_cost,
                net_sale_price=p_net,
                current_margin=curr_margin,
                new_margin=new_margin,
                change_pp=(new_margin - curr_margin) * 100.0,
                below_threshold=below,
                breakeven_increases=breakevens,
            )
        )

    return ScenarioSummary(
        results=results,
        affected_count=affected_count,
        below_count=below_count,
    )
