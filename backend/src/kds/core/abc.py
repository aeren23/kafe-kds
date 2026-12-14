"""ABC inventory classification (Eq 2.13)."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class AbcInput:
    """Input record for ABC classification."""

    code: str
    annual_demand: float
    unit_price: float


@dataclass(frozen=True, slots=True)
class AbcResult:
    """ABC classification result for one ingredient."""

    code: str
    annual_demand: float
    annual_value: float
    share: float
    previous_cumulative_share: float
    cumulative_share_incl: float
    abc_class: str


def classify_abc(
    items: list[AbcInput],
    abc_a: float = 0.80,
    abc_b: float = 0.95,
) -> list[AbcResult]:
    """Classify items by annual consumption value V_j = D_j * c_j.

    Items are sorted descending by V_j (tie-broken ascending by code).
    Classification uses the cumulative share BEFORE the current item:
    < abc_a -> 'A', < abc_b -> 'B', otherwise 'C'.
    """
    enriched = [
        (item.code, item.annual_demand, item.annual_demand * item.unit_price) for item in items
    ]
    enriched.sort(key=lambda x: (-x[2], x[0]))

    total_value = sum(v for _, _, v in enriched)
    results: list[AbcResult] = []
    running = 0.0

    for code, annual_demand, value in enriched:
        share = (value / total_value) if total_value > 0.0 else 0.0
        prev_cum = running
        cum_incl = prev_cum + share
        running = cum_incl

        if prev_cum < abc_a:
            cls = "A"
        elif prev_cum < abc_b:
            cls = "B"
        else:
            cls = "C"

        results.append(
            AbcResult(
                code=code,
                annual_demand=annual_demand,
                annual_value=value,
                share=share,
                previous_cumulative_share=prev_cum,
                cumulative_share_incl=cum_incl,
                abc_class=cls,
            )
        )

    return results
