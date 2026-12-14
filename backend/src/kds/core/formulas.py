"""Core mathematical equations from Thesis Section 2.3 (no rounding applied)."""

from __future__ import annotations

import math
from collections.abc import Iterable


def gross_qty(net_quantity: float, waste_rate: float) -> float:
    """Eq (2.1): b_ij = q_ij / (1 - f_j)."""
    if not (0.0 <= waste_rate < 1.0):
        raise ValueError(f"waste_rate must be in [0, 1), got {waste_rate}")
    if net_quantity < 0.0:
        raise ValueError(f"net_quantity must be non-negative, got {net_quantity}")
    return net_quantity / (1.0 - waste_rate)


def daily_demand(sales_and_gross: Iterable[tuple[float, float]]) -> float:
    """Eq (2.2): d_bar_j = sum_i s_i * b_ij."""
    return sum(s * b for s, b in sales_and_gross)


def sigma(cv: float, d_bar: float) -> float:
    """Eq (2.3): sigma_j = CV * d_bar_j."""
    return cv * d_bar


def safety_stock(z: float, sigma_val: float, lead_time_days: float) -> float:
    """Eq (2.4): SS_j = z * sigma_j * sqrt(L_j)."""
    if lead_time_days < 0.0:
        raise ValueError(f"lead_time_days must be non-negative, got {lead_time_days}")
    return z * sigma_val * math.sqrt(lead_time_days)


def rop(d_bar: float, lead_time_days: float, ss: float) -> float:
    """Eq (2.5): ROP_j = d_bar_j * L_j + SS_j."""
    return d_bar * lead_time_days + ss


def eoq(
    d_bar: float,
    order_cost: float,
    holding_rate: float,
    unit_price: float,
    days_per_year: int = 365,
) -> float:
    """Eq (2.6): Q*_j = sqrt(2 * D_j * S_j / H_j) where D_j = N * d_bar_j, H_j = h * c_j."""
    if d_bar <= 0.0 or order_cost <= 0.0:
        return 0.0
    holding_cost = holding_rate * unit_price
    if holding_cost <= 0.0:
        return 0.0
    annual_demand = days_per_year * d_bar
    return math.sqrt(2.0 * annual_demand * order_cost / holding_cost)


def eoq_capped(q_star: float, d_bar: float, shelf_life_days: int) -> tuple[float, bool]:
    """Eq (2.7): Q~_j = min(Q*_j, d_bar_j * E_j). Returns (quantity, is_capped)."""
    if d_bar <= 0.0 or q_star <= 0.0:
        return 0.0, False
    shelf_cap = d_bar * shelf_life_days
    if q_star > shelf_cap:
        return shelf_cap, True
    return q_star, False


def coverage_days(on_hand: float, d_bar: float) -> float | None:
    """Eq (2.8): K_j = I_j / d_bar_j. Returns None when d_bar <= 0."""
    if d_bar <= 0.0:
        return None
    return on_hand / d_bar


def product_cost(gross_and_unit_price: Iterable[tuple[float, float]]) -> float:
    """Eq (2.9): C_i = sum_j b_ij * c_j."""
    return sum(b * c for b, c in gross_and_unit_price)


def net_price(menu_price: float, vat_rate: float) -> float:
    """Eq (2.10): p_i = r_i / (1 + k)."""
    return menu_price / (1.0 + vat_rate)


def margin(net_sale_price: float, cost: float) -> float:
    """Eq (2.11): m_i = (p_i - C_i) / p_i."""
    if net_sale_price <= 0.0:
        return 0.0
    return (net_sale_price - cost) / net_sale_price


def breakeven_increase(
    net_sale_price: float,
    cost: float,
    gross_qty_val: float,
    unit_price: float,
    critical_margin: float,
) -> float | None:
    """Eq (2.12): x*_ij = (p_i * (1 - m_min) - C_i) / (b_ij * c_j)."""
    denom = gross_qty_val * unit_price
    if denom <= 0.0:
        return None
    return (net_sale_price * (1.0 - critical_margin) - cost) / denom


def order_up_to(
    d_bar: float,
    review_period_days: int,
    lead_time_days: float,
    z: float,
    sigma_val: float,
) -> float:
    """Eq (2.14): Y_j = d_bar_j * (R + L_j) + z * sigma_j * sqrt(R + L_j)."""
    protection = review_period_days + lead_time_days
    return d_bar * protection + z * sigma_val * math.sqrt(protection)


def inventory_position(on_hand: float, on_order: float) -> float:
    """Eq (2.15): IP_j = I_j + O_j."""
    return on_hand + on_order


def total_cost(
    order_count: int,
    order_cost: float,
    holding_rate: float,
    unit_price: float,
    sum_daily_on_hand: float,
    spoiled_qty: float,
    days_per_year: int = 365,
) -> float:
    """Eq (2.16): TC_j = n_j * S_j + (h * c_j / 365) * sum_t I_jt + c_j * W_j."""
    ordering = order_count * order_cost
    holding = (holding_rate * unit_price / days_per_year) * sum_daily_on_hand
    spoilage = unit_price * spoiled_qty
    return ordering + holding + spoilage
