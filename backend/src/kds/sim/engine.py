"""Daily discrete-time FIFO and shelf-life inventory simulation engine (A2-A6)."""

from __future__ import annotations

import math
from collections import deque
from dataclasses import dataclass
from typing import Literal

import numpy as np

from kds.core.formulas import (
    daily_demand,
    eoq,
    eoq_capped,
    gross_qty,
    inventory_position,
    order_up_to,
    rop,
    safety_stock,
    sigma,
    total_cost,
)
from kds.data.dataset import SeedDataset
from kds.sim.config import SimulationConfig
from kds.sim.metrics import IngredientSimMetrics, ReplicationMetrics, aggregate_replication

PolicyCode = Literal["P1", "P2", "P3"]


@dataclass(slots=True)
class SimLot:
    """Simulated stock batch with expiry day."""

    received_day: int
    expiry_day: int
    remaining: float


@dataclass(frozen=True, slots=True)
class PendingOrder:
    """In-transit order arriving at start of arrival_day."""

    arrival_day: int
    quantity: float


@dataclass(frozen=True, slots=True)
class SimIngredientParams:
    """Precomputed period-start parameters for one ingredient."""

    code: str
    name: str
    unit_price: float
    order_cost: float
    lead_time_days: int
    shelf_life_days: int
    initial_stock: float
    d_bar: float
    sigma_val: float
    ss: float
    rop_val: float
    q_star: float
    q_capped: float
    y_level: float


def build_ingredient_params(
    ds: SeedDataset,
    cfg: SimulationConfig,
    *,
    service_level: float | None = None,
    lead_time_override: int | None = None,
    waste_scale: float = 1.0,
    cv_override_map: dict[str, float] | None = None,
) -> tuple[list[SimIngredientParams], np.ndarray]:
    """Build period-start ingredient parameters and BOM gross usage matrix (15 x 24)."""
    p = ds.parameters
    z_val = cfg.z_for_service(service_level) if service_level is not None else p.z

    ordered_prods = sorted(ds.products, key=lambda x: x.code)
    ordered_ings = sorted(ds.ingredients, key=lambda x: x.code)
    prod_idx = {pr.code: idx for idx, pr in enumerate(ordered_prods)}
    ing_idx = {ing.code: idx for idx, ing in enumerate(ordered_ings)}

    bom_gross = np.zeros((len(ordered_prods), len(ordered_ings)), dtype=float)
    waste_by_code = {
        ing.code: min(0.99, max(0.0, ing.waste_rate * waste_scale)) for ing in ordered_ings
    }

    for rec in ds.recipe_items:
        pi = prod_idx[rec.product_code]
        ii = ing_idx[rec.ingredient_code]
        bom_gross[pi, ii] = gross_qty(rec.net_quantity, waste_by_code[rec.ingredient_code])

    s_vec = np.array([pr.planned_daily_sales for pr in ordered_prods], dtype=float)

    params_list: list[SimIngredientParams] = []
    for j, ing in enumerate(ordered_ings):
        l_days = lead_time_override if lead_time_override is not None else ing.lead_time_days
        d_bar = daily_demand(
            (s_vec[i], bom_gross[i, j]) for i in range(len(ordered_prods)) if bom_gross[i, j] > 0
        )
        cv_val = cv_override_map[ing.code] if cv_override_map else p.cv
        sig = sigma(cv_val, d_bar)
        ss_val = safety_stock(z_val, sig, l_days)
        rop_val = rop(d_bar, l_days, ss_val)
        q_star = eoq(d_bar, ing.order_cost, p.holding_rate, ing.unit_price, p.days_per_year)
        q_cap, _is_capped = eoq_capped(q_star, d_bar, ing.shelf_life_days)
        y_level = order_up_to(d_bar, cfg.review_period, l_days, z_val, sig)

        params_list.append(
            SimIngredientParams(
                code=ing.code,
                name=ing.name,
                unit_price=ing.unit_price,
                order_cost=ing.order_cost,
                lead_time_days=l_days,
                shelf_life_days=ing.shelf_life_days,
                initial_stock=ing.initial_stock,
                d_bar=d_bar,
                sigma_val=sig,
                ss=ss_val,
                rop_val=rop_val,
                q_star=q_star,
                q_capped=q_cap,
                y_level=y_level,
            )
        )

    return params_list, bom_gross


def simulate_single_ingredient(
    *,
    ing: SimIngredientParams,
    daily_demands: np.ndarray,
    policy: PolicyCode,
    holding_rate: float,
    days_per_year: int,
    review_days: tuple[int, ...] = (1, 8, 15, 22, 29),
    aged_initial: bool = False,
) -> IngredientSimMetrics:
    """Simulate a single ingredient over len(daily_demands) days using A2-A7 rules."""
    days = len(daily_demands)
    lots: deque[SimLot] = deque()
    if ing.initial_stock > 0:
        init_life = (
            math.ceil(ing.shelf_life_days / 2) if aged_initial else ing.shelf_life_days
        )
        lots.append(SimLot(received_day=1, expiry_day=1 + init_life, remaining=ing.initial_stock))

    pending: list[PendingOrder] = []
    stockout_days = 0
    order_count = 0
    spoiled_qty = 0.0
    sum_daily_on_hand = 0.0
    total_demand = 0.0
    fulfilled = 0.0
    unmet_total = 0.0

    for day in range(1, days + 1):
        # 1. Arrivals at start of day
        still_pending: list[PendingOrder] = []
        for order in pending:
            if order.arrival_day == day:
                lots.append(
                    SimLot(
                        received_day=day,
                        expiry_day=day + ing.shelf_life_days,
                        remaining=order.quantity,
                    )
                )
            else:
                still_pending.append(order)
        pending = still_pending

        # 2. Expire overdue lots (expiry_day <= day)
        while lots and lots[0].expiry_day <= day:
            expired_lot = lots.popleft()
            if expired_lot.remaining > 1e-9:
                spoiled_qty += expired_lot.remaining

        # Also clean any non-head expired lot just in case (defensive)
        if any(lot.expiry_day <= day for lot in lots):
            fresh_lots: deque[SimLot] = deque()
            for lot in lots:
                if lot.expiry_day <= day:
                    if lot.remaining > 1e-9:
                        spoiled_qty += lot.remaining
                else:
                    fresh_lots.append(lot)
            lots = fresh_lots

        # 3. FIFO consumption
        dem = float(daily_demands[day - 1])
        total_demand += dem
        need = dem
        while need > 1e-9 and lots:
            head = lots[0]
            take = min(head.remaining, need)
            head.remaining -= take
            need -= take
            if head.remaining <= 1e-9:
                lots.popleft()

        if need > 1e-9:
            stockout_days += 1
            unmet_total += need
            fulfilled += dem - need
        else:
            fulfilled += dem

        # 4. End-of-day on-hand & inventory position
        on_hand = sum(lot.remaining for lot in lots)
        sum_daily_on_hand += on_hand
        on_order = sum(o.quantity for o in pending if o.arrival_day > day)
        ip = inventory_position(on_hand, on_order)

        # 5. Ordering policy (A4: arrives at start of day + L + 1)
        order_qty = 0.0
        if policy == "P1":
            if ip <= ing.rop_val and ing.q_capped > 0:
                order_qty = ing.q_capped
        elif policy == "P2":
            if ip <= ing.rop_val and ing.q_star > 0:
                order_qty = ing.q_star
        elif policy == "P3":
            if day in review_days and ip < ing.y_level:
                order_qty = ing.y_level - ip
        else:
            raise ValueError(f"Unknown policy: {policy}")

        if order_qty > 1e-9:
            order_count += 1
            pending.append(
                PendingOrder(
                    arrival_day=day + ing.lead_time_days + 1,
                    quantity=order_qty,
                )
            )

    ordering_cost = order_count * ing.order_cost
    holding_cost = (holding_rate * ing.unit_price / days_per_year) * sum_daily_on_hand
    spoilage_cost = ing.unit_price * spoiled_qty
    tc = total_cost(
        order_count=order_count,
        order_cost=ing.order_cost,
        holding_rate=holding_rate,
        unit_price=ing.unit_price,
        sum_daily_on_hand=sum_daily_on_hand,
        spoiled_qty=spoiled_qty,
        days_per_year=days_per_year,
    )
    avg_oh = sum_daily_on_hand / float(days)
    fill_rate = (fulfilled / total_demand) if total_demand > 0.0 else 1.0

    return IngredientSimMetrics(
        code=ing.code,
        name=ing.name,
        unit_price=ing.unit_price,
        stockout_days=stockout_days,
        order_count=order_count,
        ordering_cost=ordering_cost,
        holding_cost=holding_cost,
        spoilage_cost=spoilage_cost,
        total_cost=tc,
        spoiled_qty=spoiled_qty,
        spoilage_value=spoilage_cost,
        avg_on_hand=avg_oh,
        avg_stock_value=avg_oh * ing.unit_price,
        total_demand_qty=total_demand,
        fulfilled_qty=fulfilled,
        unmet_qty=unmet_total,
        unmet_value=unmet_total * ing.unit_price,
        fill_rate=fill_rate,
    )


def run_replication(
    *,
    scenario: str,
    rep: int,
    seed: int,
    policy: PolicyCode,
    product_demand_matrix: np.ndarray,
    ing_params: list[SimIngredientParams],
    bom_gross: np.ndarray,
    holding_rate: float,
    days_per_year: int,
    review_days: tuple[int, ...],
    aged_initial: bool = False,
) -> ReplicationMetrics:
    """Run one replication across all 24 ingredients for one policy."""
    # (30, 15) @ (15, 24) -> (30, 24)
    ing_demand_matrix = product_demand_matrix @ bom_gross
    ing_results = [
        simulate_single_ingredient(
            ing=ing_params[j],
            daily_demands=ing_demand_matrix[:, j],
            policy=policy,
            holding_rate=holding_rate,
            days_per_year=days_per_year,
            review_days=review_days,
            aged_initial=aged_initial,
        )
        for j in range(len(ing_params))
    ]
    return aggregate_replication(
        scenario=scenario,
        rep=rep,
        seed=seed,
        policy=policy,
        items=ing_results,
    )
