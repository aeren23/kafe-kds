"""Consistent API output rounding helpers (core remains unrounded)."""

from __future__ import annotations


def r_money(val: float) -> float:
    """Round currency values to 2 decimal places."""
    return round(float(val), 2)


def r_qty(val: float) -> float:
    """Round quantities and day metrics to 2 decimal places."""
    return round(float(val), 2)


def r_rate(val: float) -> float:
    """Round margins, shares, and rates to 4 decimal places."""
    return round(float(val), 4)


def r_unit_price(val: float) -> float:
    """Round unit prices to 6 decimal places to preserve ml/g precision."""
    return round(float(val), 6)
