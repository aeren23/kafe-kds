"""Unit and deterministic tests for kds.sim (demand, FIFO/expiry engine, stats)."""

from __future__ import annotations

import inspect
import json
from pathlib import Path

import numpy as np
import pytest

from kds.sim import engine as sim_engine
from kds.sim.config import SimulationConfig
from kds.sim.demand import write_demand_bundle
from kds.sim.engine import SimIngredientParams, simulate_single_ingredient
from kds.sim.stats import bootstrap_median_ci, wilcoxon_paired


def test_demand_reproducibility_same_seed_same_sha256(tmp_path: Path) -> None:
    cfg = SimulationConfig(days=30, reps=3)
    m1 = write_demand_bundle(tmp_path / "run1", cfg=cfg)
    m2 = write_demand_bundle(tmp_path / "run2", cfg=cfg)

    d1 = json.loads(m1.read_text(encoding="utf-8"))
    d2 = json.loads(m2.read_text(encoding="utf-8"))

    assert [f["sha256"] for f in d1["files"]] == [f["sha256"] for f in d2["files"]]
    assert len(d1["files"]) == 3


def test_simulation_uses_kds_core_formulas() -> None:
    src = inspect.getsource(sim_engine)
    assert "from kds.core.formulas import" in src


def test_deterministic_delivery_expiry_no_duplicate_order() -> None:
    # Constant demand 10/day for 6 days, initial_stock=25, L=1, E=3, ROP=20, Q_capped=30
    ing = SimIngredientParams(
        code="TEST",
        name="Test Madde",
        unit_price=1.0,
        order_cost=10.0,
        lead_time_days=1,
        shelf_life_days=3,
        initial_stock=25.0,
        d_bar=10.0,
        sigma_val=2.5,
        ss=5.0,
        rop_val=20.0,
        q_star=50.0,
        q_capped=30.0,
        y_level=90.0,
    )
    # Trace by hand:
    # Day 1: start=25 (exp 4). Consume 10 -> end=15 <= ROP 20 -> order 30, arrives Day 1+1+1 = 3.
    # Day 2: start=15 (exp 4). Consume 10 -> end=5, on_order=30 -> IP=35 > 20 -> NO duplicate order!
    # Day 3: arrive 30 (exp 3+3=6). Consume 10 FIFO (5 from Day 1, 5 from Day 3 -> 25 left).
    #        End=25 > 20.
    # Day 4: Day 1 lot empty; consume 10 from Day 3 lot -> 15 <= ROP -> order 30, arrives Day 6.
    # Day 5: consume 10 -> end=5, IP=35 > 20 -> no order.
    # Day 6: arrive 30 (exp 9), Day 3 lot expires (exp=6 <= 6, remaining=5 SPOILED!).
    #        Consume 10 from Day 6 lot -> 20 <= ROP -> order 30.
    dem = np.full(6, 10.0)
    res = simulate_single_ingredient(
        ing=ing,
        daily_demands=dem,
        policy="P1",
        holding_rate=0.20,
        days_per_year=365,
    )
    assert res.stockout_days == 0
    assert res.unmet_qty == 0.0
    assert res.order_count == 3  # Day 1, Day 4, Day 6 (no duplicate on Day 2 or Day 5)
    assert res.spoiled_qty == pytest.approx(5.0, abs=1e-9)


def test_deterministic_stockout_and_spoilage_on_initial_lot() -> None:
    # Initial stock 100 expires on Day 4 (E=3); demand is 10/day for 5 days, ROP=0 (never orders)
    ing = SimIngredientParams(
        code="EXP",
        name="Bozulan",
        unit_price=2.0,
        order_cost=10.0,
        lead_time_days=1,
        shelf_life_days=3,
        initial_stock=100.0,
        d_bar=10.0,
        sigma_val=0.0,
        ss=0.0,
        rop_val=-1.0,
        q_star=0.0,
        q_capped=0.0,
        y_level=0.0,
    )
    # Day 1..3: consumes 30 -> 70 left. Day 4: expiry_day=4 <= 4 -> 70 spoiled!
    # Day 4 & Day 5: demand 10 each unmet -> 2 stockout days, unmet=20, unmet_value=40.
    res = simulate_single_ingredient(
        ing=ing,
        daily_demands=np.full(5, 10.0),
        policy="P1",
        holding_rate=0.20,
        days_per_year=365,
    )
    assert res.spoiled_qty == pytest.approx(70.0, abs=1e-9)
    assert res.spoilage_value == pytest.approx(140.0, abs=1e-9)
    assert res.stockout_days == 2
    assert res.unmet_qty == pytest.approx(20.0, abs=1e-9)
    assert res.unmet_value == pytest.approx(40.0, abs=1e-9)


def test_deterministic_p3_periodic_review_quantity() -> None:
    ing = SimIngredientParams(
        code="PER",
        name="Periyodik",
        unit_price=1.0,
        order_cost=10.0,
        lead_time_days=1,
        shelf_life_days=30,
        initial_stock=25.0,
        d_bar=10.0,
        sigma_val=0.0,
        ss=0.0,
        rop_val=10.0,
        q_star=50.0,
        q_capped=50.0,
        y_level=90.0,
    )
    # Day 1 (review day): 25 - 10 = 15 -> orders 90 - 15 = 75, arrives Day 3.
    # Day 2..7: not review days, no order even if IP drops.
    # Day 8 (review day): stock = 15 + 75 - 70 = 20 -> orders 90 - 20 = 70.
    res = simulate_single_ingredient(
        ing=ing,
        daily_demands=np.full(8, 10.0),
        policy="P3",
        holding_rate=0.20,
        days_per_year=365,
        review_days=(1, 8, 15, 22, 29),
    )
    assert res.order_count == 2
    assert res.stockout_days == 0


def test_stats_wilcoxon_and_bootstrap_decision_rules() -> None:
    # Identical paired arrays -> p=1.0, all_zero=True
    same = wilcoxon_paired([5, 6, 7], [5, 6, 7])
    assert same.all_zero is True
    assert same.p_value == 1.0

    # Differing arrays
    diff_res = wilcoxon_paired(
        [1, 2, 1, 2, 1, 2, 1, 2, 1, 2],
        [10, 11, 10, 12, 9, 10, 11, 12, 10, 11],
    )
    assert diff_res.all_zero is False
    assert diff_res.p_value < 0.05
    assert diff_res.median_diff < 0

    # Bootstrap H2 decision boundaries (delta = 1.0)
    sup = bootstrap_median_ci(np.zeros(30), delta_limit=1.0)
    assert sup.decision == "SUPPORTED"

    unacc = bootstrap_median_ci(np.full(30, 3.0), delta_limit=1.0)
    assert unacc.decision == "UNACCEPTABLE_INCREASE"

    inc = bootstrap_median_ci(np.array([0.0] * 15 + [2.0] * 15), delta_limit=1.0)
    assert inc.decision == "INCONCLUSIVE"
