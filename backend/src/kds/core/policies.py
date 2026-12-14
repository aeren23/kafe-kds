"""Inventory status and reorder policy helpers."""

from __future__ import annotations

from typing import Literal

from kds.core.formulas import coverage_days

StockStatus = Literal["CRITICAL", "REORDER", "OK"]


def determine_stock_status(
    on_hand: float,
    ip: float,
    d_bar: float,
    lead_time_days: int,
    rop_val: float,
) -> StockStatus:
    """Determine stock status: CRITICAL if K <= L, else REORDER if IP <= ROP, else OK."""
    cov = coverage_days(on_hand, d_bar)
    if cov is not None and cov <= lead_time_days:
        return "CRITICAL"
    if ip <= rop_val:
        return "REORDER"
    return "OK"


def select_order_quantity(
    q_star: float,
    q_capped: float,
    is_capped: bool,
    order_policy: str,
) -> tuple[float, str]:
    """Select order quantity and Turkish reason text based on configured policy."""
    if order_policy == "eoq":
        return q_star, "IP ≤ ROP; EOQ"
    if order_policy == "shelf_life_capped":
        reason = "IP ≤ ROP; raf ömrüyle sınırlı" if is_capped else "IP ≤ ROP; EOQ"
        return q_capped, reason
    raise ValueError(f"Unknown order_policy: {order_policy}")
