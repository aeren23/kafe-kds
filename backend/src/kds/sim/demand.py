"""Synthetic Poisson demand generator with weekend seasonality (A1)."""

from __future__ import annotations

import csv
import hashlib
import json
from datetime import timedelta
from pathlib import Path

import numpy as np

from kds.data.dataset import ProductSpec, SeedDataset, load_seed_dataset
from kds.sim.config import SimulationConfig

WEEKDAY_NAMES_TR = (
    "Pazartesi",
    "Salı",
    "Çarşamba",
    "Perşembe",
    "Cuma",
    "Cumartesi",
    "Pazar",
)


def compute_day_multipliers(
    days: int,
    start_date,
    weekend_multiplier: float,
) -> np.ndarray:
    """Compute g(t) multipliers scaled so weekly mean equals 1.0."""
    base_scale = 7.0 / (5.0 + 2.0 * weekend_multiplier)
    g = np.empty(days, dtype=float)
    for idx in range(days):
        d = start_date + timedelta(days=idx)
        is_weekend = d.weekday() >= 5
        g[idx] = (weekend_multiplier * base_scale) if is_weekend else base_scale
    return g


def generate_rep_demand(
    products: list[ProductSpec],
    seed: int,
    cfg: SimulationConfig,
    weekend_multiplier: float | None = None,
) -> np.ndarray:
    """Generate a (days, n_products) integer demand matrix via one rng.poisson(lam) call."""
    ordered = sorted(products, key=lambda p: p.code)
    s_vec = np.array([p.planned_daily_sales for p in ordered], dtype=float)
    mult = weekend_multiplier if weekend_multiplier is not None else cfg.weekend_multiplier
    g_vec = compute_day_multipliers(cfg.days, cfg.start_date, mult)
    lam = np.outer(g_vec, s_vec)
    rng = np.random.default_rng(seed)
    return rng.poisson(lam)


def generate_all_reps(
    ds: SeedDataset | None = None,
    cfg: SimulationConfig | None = None,
    weekend_multiplier: float | None = None,
) -> list[tuple[int, np.ndarray]]:
    """Generate demand matrices for all cfg.reps replications."""
    dataset = ds or load_seed_dataset()
    conf = cfg or SimulationConfig()
    ordered = sorted(dataset.products, key=lambda p: p.code)
    return [
        (
            conf.seed_start + r,
            generate_rep_demand(
                ordered,
                conf.seed_start + r,
                conf,
                weekend_multiplier=weekend_multiplier,
            ),
        )
        for r in range(conf.reps)
    ]


def write_demand_bundle(
    out_dir: Path,
    ds: SeedDataset | None = None,
    cfg: SimulationConfig | None = None,
) -> Path:
    """Write 30 synthetic demand CSVs and manifest.json with SHA256 hashes."""
    dataset = ds or load_seed_dataset()
    conf = cfg or SimulationConfig()
    ordered_products = sorted(dataset.products, key=lambda p: p.code)
    reps = generate_all_reps(dataset, conf)

    out_dir.mkdir(parents=True, exist_ok=True)
    file_entries = []

    for rep_idx, (seed, mat) in enumerate(reps, start=1):
        fname = f"rep_{rep_idx:02d}_seed_{seed}.csv"
        fpath = out_dir / fname
        with fpath.open("w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(["seed", "day", "date", "weekday", "product_code", "quantity"])
            for day_idx in range(conf.days):
                cur_date = conf.start_date + timedelta(days=day_idx)
                wname = WEEKDAY_NAMES_TR[cur_date.weekday()]
                for p_idx, prod in enumerate(ordered_products):
                    writer.writerow(
                        [
                            seed,
                            day_idx + 1,
                            cur_date.isoformat(),
                            wname,
                            prod.code,
                            int(mat[day_idx, p_idx]),
                        ]
                    )

        digest = hashlib.sha256(fpath.read_bytes()).hexdigest()
        file_entries.append(
            {
                "rep": rep_idx,
                "seed": seed,
                "filename": fname,
                "sha256": digest,
                "total_units": int(mat.sum()),
            }
        )

    manifest = {
        "days": conf.days,
        "reps": conf.reps,
        "seed_start": conf.seed_start,
        "start_date": conf.start_date.isoformat(),
        "weekend_multiplier": conf.weekend_multiplier,
        "product_order": [p.code for p in ordered_products],
        "files": file_entries,
    }
    manifest_path = out_dir / "manifest.json"
    manifest_path.write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    return manifest_path
