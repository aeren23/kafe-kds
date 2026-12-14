"""Simulation experiment runner and statistical report generator."""

from __future__ import annotations

import csv
import json
from collections import defaultdict
from dataclasses import asdict, dataclass
from pathlib import Path

import numpy as np

from kds.data.dataset import SeedDataset, load_seed_dataset
from kds.sim.config import SimulationConfig
from kds.sim.demand import generate_all_reps
from kds.sim.engine import PolicyCode, build_ingredient_params, run_replication
from kds.sim.metrics import ReplicationMetrics
from kds.sim.stats import bootstrap_median_ci, wilcoxon_paired


@dataclass(frozen=True, slots=True)
class ScenarioSpec:
    """Definition of a single simulation experiment scenario."""

    name: str
    description: str
    service_level: float | None = None
    lead_time_override: int | None = None
    waste_scale: float = 1.0
    use_realized_cv: bool = False
    aged_initial: bool = False
    weekend_multiplier: float | None = None


SCENARIOS: dict[str, ScenarioSpec] = {
    "base": ScenarioSpec("base", "Baz senaryo (Tablo B.1/B.2 parametreleri)"),
    "service_90": ScenarioSpec("service_90", "Servis düzeyi %90 (z = 1.28)", service_level=0.90),
    "service_99": ScenarioSpec("service_99", "Servis düzeyi %99 (z = 2.33)", service_level=0.99),
    "lead_1": ScenarioSpec(
        "lead_1", "Tedarik süresi tüm ham maddelerde L = 1 gün", lead_time_override=1
    ),
    "lead_2": ScenarioSpec(
        "lead_2", "Tedarik süresi tüm ham maddelerde L = 2 gün", lead_time_override=2
    ),
    "lead_4": ScenarioSpec(
        "lead_4", "Tedarik süresi tüm ham maddelerde L = 4 gün", lead_time_override=4
    ),
    "waste_050": ScenarioSpec("waste_050", "Fire oranları %50 azaltılmış (×0.5)", waste_scale=0.5),
    "waste_150": ScenarioSpec("waste_150", "Fire oranları %50 artırılmış (×1.5)", waste_scale=1.5),
    "realized_cv": ScenarioSpec(
        "realized_cv",
        "Varsayılan CV=0.25 yerine gerçekleşen CV_j ile güvenlik stoğu",
        use_realized_cv=True,
    ),
    "aged_initial": ScenarioSpec(
        "aged_initial",
        "Başlangıç partileri raf ömrünün yarısını doldurmuş",
        aged_initial=True,
    ),
    "weekend_12": ScenarioSpec("weekend_12", "Hafta sonu çarpanı 1.2", weekend_multiplier=1.2),
    "weekend_16": ScenarioSpec("weekend_16", "Hafta sonu çarpanı 1.6", weekend_multiplier=1.6),
}

POLICIES: tuple[PolicyCode, ...] = ("P1", "P2", "P3")


def compute_realized_cv(
    ds: SeedDataset,
    cfg: SimulationConfig,
) -> list[dict[str, object]]:
    """Compute realized CV_j = std(ddof=1) / mean across 30x30 base demand pool."""
    reps = generate_all_reps(ds, cfg)
    ing_params, bom_gross = build_ingredient_params(ds, cfg)
    pooled = np.vstack([mat @ bom_gross for _seed, mat in reps])  # (900, 24)

    rows: list[dict[str, object]] = []
    for j, ing in enumerate(ing_params):
        col = pooled[:, j]
        mean_val = float(np.mean(col))
        std_val = float(np.std(col, ddof=1))
        cv_val = (std_val / mean_val) if mean_val > 0.0 else 0.0
        rows.append(
            {
                "code": ing.code,
                "name": ing.name,
                "planned_d_bar": round(ing.d_bar, 4),
                "realized_mean": round(mean_val, 4),
                "realized_std": round(std_val, 4),
                "assumed_cv": ds.parameters.cv,
                "realized_cv": round(cv_val, 6),
            }
        )
    return rows


def run_experiments(
    scenario: str = "base",
    out_dir: Path = Path("sim_output/run"),
    ds: SeedDataset | None = None,
    cfg: SimulationConfig | None = None,
) -> Path:
    """Run selected simulation scenario(s), write CSVs, and execute statistical analysis."""
    dataset = ds or load_seed_dataset()
    conf = cfg or SimulationConfig()

    if scenario == "all":
        selected = list(SCENARIOS.values())
    elif scenario in SCENARIOS:
        selected = [SCENARIOS[scenario]]
    else:
        raise ValueError(
            f"Bilinmeyen senaryo: {scenario}. Seçenekler: base, all, {list(SCENARIOS)}"
        )

    out_dir.mkdir(parents=True, exist_ok=True)

    # Compute realized CV table from base demand series
    realized_cv_rows = compute_realized_cv(dataset, conf)
    realized_cv_map = {str(r["code"]): float(r["realized_cv"]) for r in realized_cv_rows}
    with (out_dir / "realized_cv.csv").open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(realized_cv_rows[0].keys()))
        writer.writeheader()
        writer.writerows(realized_cv_rows)

    # Cache demand series per weekend multiplier so paired comparisons share exact matrices
    demand_cache: dict[float, list[tuple[int, np.ndarray]]] = {}
    all_rep_results: list[ReplicationMetrics] = []

    for spec in selected:
        mult = (
            spec.weekend_multiplier
            if spec.weekend_multiplier is not None
            else conf.weekend_multiplier
        )
        if mult not in demand_cache:
            demand_cache[mult] = generate_all_reps(dataset, conf, weekend_multiplier=mult)
        reps = demand_cache[mult]

        ing_params, bom_gross = build_ingredient_params(
            dataset,
            conf,
            service_level=spec.service_level,
            lead_time_override=spec.lead_time_override,
            waste_scale=spec.waste_scale,
            cv_override_map=realized_cv_map if spec.use_realized_cv else None,
        )

        for rep_idx, (seed, prod_mat) in enumerate(reps, start=1):
            for pol in POLICIES:
                rep_res = run_replication(
                    scenario=spec.name,
                    rep=rep_idx,
                    seed=seed,
                    policy=pol,
                    product_demand_matrix=prod_mat,
                    ing_params=ing_params,
                    bom_gross=bom_gross,
                    holding_rate=dataset.parameters.holding_rate,
                    days_per_year=dataset.parameters.days_per_year,
                    review_days=conf.review_days,
                    aged_initial=spec.aged_initial,
                )
                all_rep_results.append(rep_res)

    # Write results_long.csv
    long_path = out_dir / "results_long.csv"
    with long_path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(
            [
                "scenario",
                "rep",
                "seed",
                "policy",
                "total_stockout_days",
                "total_orders",
                "ordering_cost",
                "holding_cost",
                "spoilage_cost",
                "total_cost",
                "spoilage_value",
                "avg_stock_value",
                "total_demand_value",
                "fulfilled_value",
                "unmet_value",
                "fill_rate_value",
            ]
        )
        for r in all_rep_results:
            writer.writerow(
                [
                    r.scenario,
                    r.rep,
                    r.seed,
                    r.policy,
                    r.total_stockout_days,
                    r.total_orders,
                    round(r.ordering_cost, 4),
                    round(r.holding_cost, 4),
                    round(r.spoilage_cost, 4),
                    round(r.total_cost, 4),
                    round(r.spoilage_value, 4),
                    round(r.avg_stock_value, 4),
                    round(r.total_demand_value, 4),
                    round(r.fulfilled_value, 4),
                    round(r.unmet_value, 4),
                    round(r.fill_rate_value, 6),
                ]
            )

    # Write per_ingredient.csv
    per_ing_path = out_dir / "per_ingredient.csv"
    with per_ing_path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(
            [
                "scenario",
                "rep",
                "seed",
                "policy",
                "code",
                "name",
                "stockout_days",
                "order_count",
                "ordering_cost",
                "holding_cost",
                "spoilage_cost",
                "total_cost",
                "spoiled_qty",
                "spoilage_value",
                "avg_on_hand",
                "avg_stock_value",
                "total_demand_qty",
                "fulfilled_qty",
                "unmet_qty",
                "unmet_value",
                "fill_rate",
            ]
        )
        for r in all_rep_results:
            for item in r.per_ingredient:
                writer.writerow(
                    [
                        r.scenario,
                        r.rep,
                        r.seed,
                        r.policy,
                        item.code,
                        item.name,
                        item.stockout_days,
                        item.order_count,
                        round(item.ordering_cost, 4),
                        round(item.holding_cost, 4),
                        round(item.spoilage_cost, 4),
                        round(item.total_cost, 4),
                        round(item.spoiled_qty, 4),
                        round(item.spoilage_value, 4),
                        round(item.avg_on_hand, 4),
                        round(item.avg_stock_value, 4),
                        round(item.total_demand_qty, 4),
                        round(item.fulfilled_qty, 4),
                        round(item.unmet_qty, 4),
                        round(item.unmet_value, 4),
                        round(item.fill_rate, 6),
                    ]
                )

    analyze_run_dir(out_dir, conf)
    return out_dir


def analyze_run_dir(run_dir: Path, cfg: SimulationConfig | None = None) -> Path:
    """Read results_long.csv + per_ingredient.csv and generate tests.json + summary.md."""
    conf = cfg or SimulationConfig()

    by_scenario: dict[str, dict[str, dict[int, dict[str, float]]]] = defaultdict(
        lambda: defaultdict(dict)
    )
    with (run_dir / "results_long.csv").open(newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            scen = row["scenario"]
            pol = row["policy"]
            rep = int(row["rep"])
            by_scenario[scen][pol][rep] = {
                "stockout_days": float(row["total_stockout_days"]),
                "total_cost": float(row["total_cost"]),
                "ordering_cost": float(row["ordering_cost"]),
                "holding_cost": float(row["holding_cost"]),
                "spoilage_value": float(row["spoilage_value"]),
                "avg_stock_value": float(row["avg_stock_value"]),
                "unmet_value": float(row["unmet_value"]),
                "fill_rate_value": float(row["fill_rate_value"]),
            }

    # Load per-ingredient data for H15 (Krema) and H20 (Tost ekmeği)
    short_shelf: dict[str, dict[str, dict[str, list[dict[str, float]]]]] = defaultdict(
        lambda: defaultdict(lambda: defaultdict(list))
    )
    per_ing_file = run_dir / "per_ingredient.csv"
    if per_ing_file.exists():
        with per_ing_file.open(newline="", encoding="utf-8") as f:
            for row in csv.DictReader(f):
                if row["code"] in {"H15", "H20"}:
                    short_shelf[row["scenario"]][row["code"]][row["policy"]].append(
                        {
                            "stockout_days": float(row["stockout_days"]),
                            "spoiled_qty": float(row["spoiled_qty"]),
                            "spoilage_value": float(row["spoilage_value"]),
                            "total_cost": float(row["total_cost"]),
                        }
                    )

    tests_output: dict[str, object] = {"scenarios": {}}
    md_lines: list[str] = [
        "# Simülasyon Sonuçları ve İstatistiksel Analiz Özeti",
        "",
        f"- **Tekrar sayısı:** {conf.reps} "
        f"(tohumlar `{conf.seed_start}`–`{conf.seed_start + conf.reps - 1}`)",
        f"- **Dönem:** {conf.days} gün (Başlangıç: Pazartesi `{conf.start_date.isoformat()}`)",
        f"- **Anlamlılık düzeyi:** $\\alpha = {conf.alpha}$ | "
        f"**H2 eşdeğerlik sınırı:** $\\delta = {conf.delta_stockout_days}$ gün | "
        f"**Bootstrap:** $B = {conf.bootstrap_resamples}$ (tohum `{conf.bootstrap_seed}`)",
        "",
    ]

    for scen_name, pol_map in by_scenario.items():
        reps = sorted(pol_map["P1"].keys())
        p1 = {m: np.array([pol_map["P1"][r][m] for r in reps]) for m in pol_map["P1"][reps[0]]}
        p2 = {m: np.array([pol_map["P2"][r][m] for r in reps]) for m in pol_map["P2"][reps[0]]}
        p3 = {m: np.array([pol_map["P3"][r][m] for r in reps]) for m in pol_map["P3"][reps[0]]}

        h1_stockout = wilcoxon_paired(p1["stockout_days"], p3["stockout_days"])
        h1_cost = wilcoxon_paired(p1["total_cost"], p3["total_cost"])
        h1_spoilage = wilcoxon_paired(p1["spoilage_value"], p3["spoilage_value"])

        h2_spoilage = wilcoxon_paired(p1["spoilage_value"], p2["spoilage_value"])
        h2_delta_ci = bootstrap_median_ci(
            p1["stockout_days"] - p2["stockout_days"],
            n_resamples=conf.bootstrap_resamples,
            seed=conf.bootstrap_seed,
            delta_limit=conf.delta_stockout_days,
        )

        def _summary_stats(arr: np.ndarray) -> dict[str, float]:
            q25, med, q75 = np.percentile(arr, [25.0, 50.0, 75.0])
            return {
                "mean": round(float(np.mean(arr)), 2),
                "median": round(float(med), 2),
                "iqr": round(float(q75 - q25), 2),
            }

        policy_summaries = {}
        for pcode, pdata in (("P1", p1), ("P2", p2), ("P3", p3)):
            policy_summaries[pcode] = {k: _summary_stats(v) for k, v in pdata.items()}

        desc = SCENARIOS[scen_name].description if scen_name in SCENARIOS else scen_name
        scen_tests = {
            "description": desc,
            "policy_summaries": policy_summaries,
            "H1_P1_vs_P3": {
                "stockout_days": asdict(h1_stockout),
                "total_cost": asdict(h1_cost),
                "spoilage_value": asdict(h1_spoilage),
            },
            "H2_P1_vs_P2": {
                "spoilage_value": asdict(h2_spoilage),
                "stockout_days_delta_bootstrap": asdict(h2_delta_ci),
            },
        }
        tests_output["scenarios"][scen_name] = scen_tests  # type: ignore[index]

        md_lines.append(f"## Senaryo: `{scen_name}` — {scen_tests['description']}")
        md_lines.append("")
        md_lines.append(
            "| Politika | Stoksuz Gün (Medyan [IQR]) | Toplam Maliyet TL (Medyan [IQR]) | "
            "Bozulma TL (Medyan [IQR]) | Ort. Stok Değeri TL (Ort.) | "
            "Kayıp Talep TL (Ort.) | Karşılama Oranı (Ort.) |"
        )
        md_lines.append("|---|---:|---:|---:|---:|---:|---:|")
        for pcode in ("P1", "P2", "P3"):
            ps = policy_summaries[pcode]
            so_med = ps["stockout_days"]["median"]
            so_iqr = ps["stockout_days"]["iqr"]
            tc_med = ps["total_cost"]["median"]
            tc_iqr = ps["total_cost"]["iqr"]
            sp_med = ps["spoilage_value"]["median"]
            sp_iqr = ps["spoilage_value"]["iqr"]
            md_lines.append(
                f"| {pcode} | {so_med:.2f} [{so_iqr:.2f}] | "
                f"{tc_med:.2f} [{tc_iqr:.2f}] | "
                f"{sp_med:.2f} [{sp_iqr:.2f}] | "
                f"{ps['avg_stock_value']['mean']:.2f} | "
                f"{ps['unmet_value']['mean']:.2f} | "
                f"{ps['fill_rate_value']['mean'] * 100:.2f}% |"
            )
        md_lines.append("")
        md_lines.append(
            f"- **H1 (P1 vs P3 — Stoksuz gün):** medyan fark = `{h1_stockout.median_diff:.2f}` "
            f"(IQR `{h1_stockout.iqr_diff:.2f}`), Wilcoxon $p = {h1_stockout.p_value:.6g}$"
        )
        md_lines.append(
            f"- **H1 (P1 vs P3 — Toplam maliyet):** medyan fark = `{h1_cost.median_diff:.2f}` TL "
            f"(IQR `{h1_cost.iqr_diff:.2f}`), Wilcoxon $p = {h1_cost.p_value:.6g}$"
        )
        md_lines.append(
            f"- **H2 (P1 vs P2 — Bozulma değeri):** "
            f"medyan fark = `{h2_spoilage.median_diff:.2f}` TL, "
            f"Wilcoxon $p = {h2_spoilage.p_value:.6g}$"
        )
        md_lines.append(
            f"- **H2 (P1 vs P2 — $\\Delta$ stoksuz gün %95 bootstrap GA):** "
            f"gözlenen medyan = `{h2_delta_ci.observed_median:.2f}`, "
            f"GA = `[{h2_delta_ci.ci_low:.2f}, {h2_delta_ci.ci_high:.2f}]` "
            f"→ **{h2_delta_ci.decision_tr}**"
        )
        md_lines.append("")

        # Special P3 vs P1/P2 table for Krema (H15) & Tost ekmeği (H20) on base scenario
        if scen_name == "base" and scen_name in short_shelf:
            md_lines.append(
                "### Kısa Raf Ömürlü Kalemler "
                "(H15 Krema [E=3] ve H20 Tost Ekmeği [E=5]) — P1 vs P2 vs P3"
            )
            md_lines.append("")
            md_lines.append(
                "| Kalem | Politika | Ort. Stoksuz Gün | Ort. Bozulma Miktarı | "
                "Ort. Bozulma TL | Ort. Toplam Maliyet TL |"
            )
            md_lines.append("|---|---|---:|---:|---:|---:|")
            for code_k, label_k in (("H15", "H15 Krema (E=3)"), ("H20", "H20 Tost ekmeği (E=5)")):
                for pcode in ("P1", "P2", "P3"):
                    rows_k = short_shelf[scen_name][code_k][pcode]
                    avg_so = float(np.mean([x["stockout_days"] for x in rows_k]))
                    avg_spq = float(np.mean([x["spoiled_qty"] for x in rows_k]))
                    avg_spv = float(np.mean([x["spoilage_value"] for x in rows_k]))
                    avg_tc = float(np.mean([x["total_cost"] for x in rows_k]))
                    md_lines.append(
                        f"| {label_k} | {pcode} | {avg_so:.2f} | {avg_spq:.2f} | "
                        f"{avg_spv:.2f} | {avg_tc:.2f} |"
                    )
            md_lines.append("")

    # Append realized CV table if present
    rcv_path = run_dir / "realized_cv.csv"
    if rcv_path.exists():
        md_lines.append("## Gerçekleşen CV Değerleri (30×30 = 900 Ham Madde-Günü Havuzu)")
        md_lines.append("")
        md_lines.append(
            "| Kod | Ham Madde | Planlanan $\\bar{d}$ | Gerçekleşen Ort. | "
            "Gerçekleşen Std | Varsayılan CV | Gerçekleşen CV |"
        )
        md_lines.append("|---|---|---:|---:|---:|---:|---:|")
        with rcv_path.open(newline="", encoding="utf-8") as f:
            for r in csv.DictReader(f):
                md_lines.append(
                    f"| {r['code']} | {r['name']} | {float(r['planned_d_bar']):.2f} | "
                    f"{float(r['realized_mean']):.2f} | {float(r['realized_std']):.2f} | "
                    f"{float(r['assumed_cv']):.2f} | {float(r['realized_cv']):.4f} |"
                )
        md_lines.append("")

    (run_dir / "tests.json").write_text(
        json.dumps(tests_output, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    summary_path = run_dir / "summary.md"
    summary_path.write_text("\n".join(md_lines) + "\n", encoding="utf-8")
    return summary_path
