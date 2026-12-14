"""Centralized simulation assumptions and experiment configuration (A1-A8)."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date


@dataclass(frozen=True, slots=True)
class SimulationConfig:
    """Single source of truth for simulation assumptions (docs/simulation_assumptions.md)."""

    days: int = 30
    reps: int = 30
    seed_start: int = 2026001
    start_date: date = date(2027, 1, 4)  # Monday
    weekend_multiplier: float = 1.4
    review_period: int = 7
    review_days: tuple[int, ...] = (1, 8, 15, 22, 29)
    z_by_service: dict[float, float] = field(
        default_factory=lambda: {0.90: 1.28, 0.95: 1.65, 0.99: 2.33}
    )
    bootstrap_resamples: int = 10000
    bootstrap_seed: int = 2026
    delta_stockout_days: float = 1.0
    alpha: float = 0.05

    def z_for_service(self, service_level: float) -> float:
        """Return standard normal z value from Thesis Table B.1 / A8."""
        key = round(service_level, 2)
        if key not in self.z_by_service:
            raise ValueError(f"Unsupported service_level: {service_level}")
        return self.z_by_service[key]
