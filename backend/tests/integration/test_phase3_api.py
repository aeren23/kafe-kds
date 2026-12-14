"""Integration tests for Phase 3 API (G13-G14) and scenario report CLI."""

import csv
import time as pytime
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from typer.testing import CliRunner

from kds.cli import app as cli_app
from kds.db.models import Ingredient, PriceHistory, Product, RecipeItem, Sale, StockMovement


def test_abc_analysis_endpoint_matches_golden(client: TestClient) -> None:
    resp = client.get("/analysis/abc")
    assert resp.status_code == 200
    data = resp.json()

    assert data["counts"] == {"A": 7, "B": 7, "C": 10}
    assert data["abc_a_limit"] == 0.8
    assert data["abc_b_limit"] == 0.95
    assert len(data["items"]) == 24
    assert len(data["pareto"]) == 24

    # Verify descending Pareto order
    values = [p["annual_value"] for p in data["pareto"]]
    assert values == sorted(values, reverse=True)

    by_code = {it["code"]: it for it in data["items"]}
    milk = by_code["H01"]
    assert milk["rank"] == 2
    assert milk["annual_value"] == pytest.approx(264016.67, abs=0.05)
    assert milk["share"] == pytest.approx(0.2156, abs=0.0005)
    assert milk["previous_cumulative_share"] == pytest.approx(0.2575, abs=0.0005)
    assert milk["abc_class"] == "A"


def test_price_increase_scenario_ek_a5_and_read_only(
    client: TestClient, db_session: Session
) -> None:
    ings = {i["code"]: i for i in client.get("/ingredients").json()}
    milk_id = ings["H01"]["id"]

    # Snapshot DB counts and milk package price before scenario
    before_price = float(db_session.get(Ingredient, milk_id).package_price)  # type: ignore[union-attr]
    before_hist = db_session.scalar(select(func.count(PriceHistory.id)))
    before_sales = db_session.scalar(select(func.count(Sale.id)))
    before_movs = db_session.scalar(select(func.count(StockMovement.id)))

    # Milk +20% with default threshold (0.60)
    resp = client.post(
        "/scenarios/price-increase",
        json={"changes": [{"ingredient_id": milk_id, "rate": 0.20}], "only_affected": True},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["read_only"] is True
    assert body["threshold"] == 0.6
    assert body["affected_count"] == 6
    assert body["below_count"] == 0
    assert len(body["items"]) == 6

    by_code = {it["code"]: it for it in body["items"]}
    latte = by_code["U01"]
    assert latte["current_cost"] == 39.8
    assert latte["new_cost"] == pytest.approx(43.96, abs=0.01)
    assert latte["current_margin"] == pytest.approx(0.7811, abs=0.0005)
    assert latte["new_margin"] == pytest.approx(0.7582, abs=0.0005)
    assert latte["change_pp"] == pytest.approx(-2.29, abs=0.02)
    assert latte["breakeven_increases"]["H01"] == pytest.approx(1.5806, abs=0.005)
    assert by_code["U09"]["new_margin"] == pytest.approx(0.7581, abs=0.0005)

    # Higher thresholds (0.76 and 0.80) produce warnings without modifying DB
    r76 = client.post(
        "/scenarios/price-increase",
        json={"changes": [{"ingredient_id": milk_id, "rate": 0.20}], "threshold": 0.76},
    )
    assert r76.status_code == 200
    assert r76.json()["below_count"] == 2  # U01 (0.7582) and U09 (0.7581)

    r80 = client.post(
        "/scenarios/price-increase",
        json={"changes": [{"ingredient_id": milk_id, "rate": 0.20}], "threshold": 0.80},
    )
    assert r80.status_code == 200
    assert r80.json()["below_count"] == 3  # U01, U09, U10 (0.7889)

    # Confirm zero mutations
    db_session.expire_all()
    assert float(db_session.get(Ingredient, milk_id).package_price) == before_price  # type: ignore[union-attr]
    assert db_session.scalar(select(func.count(PriceHistory.id))) == before_hist
    assert db_session.scalar(select(func.count(Sale.id))) == before_sales
    assert db_session.scalar(select(func.count(StockMovement.id))) == before_movs


def test_cli_report_scenarios_csv(tmp_path: Path) -> None:
    out_csv = tmp_path / "scenarios.csv"
    runner = CliRunner()
    res = runner.invoke(cli_app, ["report", "scenarios", "--out", str(out_csv)])
    assert res.exit_code == 0, res.output
    assert out_csv.exists()

    with out_csv.open(newline="", encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))

    # 65 recipe rows (each ingredient-product pair) * 4 rates * 3 thresholds = 780 rows
    assert len(rows) == 65 * 4 * 3
    h01_20_60 = [
        r
        for r in rows
        if r["ingredient_code"] == "H01"
        and r["rate"] == "0.20"
        and r["threshold"] == "0.60"
        and r["product_code"] == "U01"
    ]
    assert len(h01_20_60) == 1
    assert float(h01_20_60[0]["new_margin"]) == pytest.approx(0.7582, abs=0.0005)
    assert h01_20_60[0]["below_threshold"] == "False"


@pytest.mark.perf
def test_perf_100_product_scenario_under_2s(
    client: TestClient, db_session: Session
) -> None:
    milk = db_session.scalar(select(Ingredient).where(Ingredient.code == "H01"))
    coffee = db_session.scalar(select(Ingredient).where(Ingredient.code == "H03"))
    assert milk is not None and coffee is not None

    for idx in range(1, 90):
        p = Product(
            code=f"PERF{idx:03d}",
            name=f"Perf Ürün {idx}",
            menu_price=200.0,
            planned_daily_sales=1.0,
            active=True,
        )
        db_session.add(p)
        db_session.flush()
        db_session.add(RecipeItem(product_id=p.id, ingredient_id=milk.id, net_quantity=200.0))
        db_session.add(RecipeItem(product_id=p.id, ingredient_id=coffee.id, net_quantity=18.0))
    db_session.commit()

    t0 = pytime.perf_counter()
    resp = client.post(
        "/scenarios/price-increase",
        json={"changes": [{"ingredient_id": milk.id, "rate": 0.25}]},
    )
    elapsed = pytime.perf_counter() - t0
    assert resp.status_code == 200
    assert len(resp.json()["items"]) >= 100
    assert elapsed < 2.0, f"100+ product scenario took {elapsed:.3f}s (>= 2.0s)"
