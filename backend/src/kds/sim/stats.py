"""Statistical tests: two-sided paired Wilcoxon and 95% percentile bootstrap (H1, H2)."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from scipy.stats import wilcoxon


@dataclass(frozen=True, slots=True)
class WilcoxonResult:
    """Paired two-sided Wilcoxon signed-rank test summary."""

    n: int
    statistic: float
    p_value: float
    median_diff: float
    iqr_diff: float
    q25_diff: float
    q75_diff: float
    all_zero: bool
    note: str | None


@dataclass(frozen=True, slots=True)
class BootstrapDeltaResult:
    """95% percentile bootstrap CI for median paired difference Delta = P1 - P2."""

    n: int
    n_resamples: int
    seed: int
    delta_limit: float
    observed_median: float
    ci_low: float
    ci_high: float
    decision: str
    decision_tr: str


def wilcoxon_paired(x: np.ndarray | list[float], y: np.ndarray | list[float]) -> WilcoxonResult:
    """Run two-sided Wilcoxon signed-rank test on paired arrays (x - y)."""
    x_arr = np.asarray(x, dtype=float)
    y_arr = np.asarray(y, dtype=float)
    if x_arr.shape != y_arr.shape:
        raise ValueError("Paired arrays must have identical shape.")
    diff = x_arr - y_arr
    n = len(diff)

    if np.allclose(diff, 0.0, atol=1e-12):
        return WilcoxonResult(
            n=n,
            statistic=0.0,
            p_value=1.0,
            median_diff=0.0,
            iqr_diff=0.0,
            q25_diff=0.0,
            q75_diff=0.0,
            all_zero=True,
            note="Tüm eşleştirilmiş farklar sıfır; iki politika özdeş.",
        )

    res = wilcoxon(x_arr, y_arr, alternative="two-sided")
    q25, med, q75 = np.percentile(diff, [25.0, 50.0, 75.0])
    return WilcoxonResult(
        n=n,
        statistic=float(res.statistic),
        p_value=float(res.pvalue),
        median_diff=float(med),
        iqr_diff=float(q75 - q25),
        q25_diff=float(q25),
        q75_diff=float(q75),
        all_zero=False,
        note=None,
    )


def bootstrap_median_ci(
    diff: np.ndarray | list[float],
    *,
    n_resamples: int = 10000,
    seed: int = 2026,
    delta_limit: float = 1.0,
) -> BootstrapDeltaResult:
    """Compute 95% percentile bootstrap CI for median(diff) and evaluate H2 delta rule."""
    arr = np.asarray(diff, dtype=float)
    n = len(arr)
    observed = float(np.median(arr))

    rng = np.random.default_rng(seed)
    idx = rng.integers(0, n, size=(n_resamples, n))
    boot_medians = np.median(arr[idx], axis=1)
    ci_low, ci_high = (float(v) for v in np.percentile(boot_medians, [2.5, 97.5]))

    if ci_high <= delta_limit:
        decision = "SUPPORTED"
        decision_tr = "H2 desteklenir (üst sınır <= δ; stoksuz gün artışı kabul edilebilir)."
    elif ci_low > delta_limit:
        decision = "UNACCEPTABLE_INCREASE"
        decision_tr = "Kabul edilemeyecek artış (alt sınır > δ; güvenlik stoğu ayarı önerilir)."
    else:
        decision = "INCONCLUSIVE"
        decision_tr = "Belirsiz (güven aralığı δ = 1 gün sınırını içeriyor)."

    return BootstrapDeltaResult(
        n=n,
        n_resamples=n_resamples,
        seed=seed,
        delta_limit=delta_limit,
        observed_median=observed,
        ci_low=ci_low,
        ci_high=ci_high,
        decision=decision,
        decision_tr=decision_tr,
    )
