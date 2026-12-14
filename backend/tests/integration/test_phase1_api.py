"""Integration tests for Phase 1 API (G1-G5)."""

import csv
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

FIXTURE_DIR = Path(__file__).resolve().parents[1] / "fixtures"


def _load_golden_products() -> dict[str, dict[str, str]]:
    with (FIXTURE_DIR / "golden_products.csv").open(newline="", encoding="utf-8") as f:
        return {r["code"]: r for r in csv.DictReader(f)}


def test_health_and_seed_counts(client: TestClient) -> None:
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.json() == {"status": "ok", "database": "ok"}

    ings = client.get("/ingredients").json()
    prods = client.get("/products").json()
    assert len(ings) == 24
    assert len(prods) == 15


def test_product_costs_match_golden(client: TestClient) -> None:
    golden = _load_golden_products()
    resp = client.get("/products/costs")
    assert resp.status_code == 200
    data = resp.json()
    assert data["threshold"] == 0.6
    items = data["items"]
    assert len(items) == 15

    for item in items:
        g = golden[item["code"]]
        assert item["net_price"] == pytest.approx(round(float(g["net_price"]), 2), abs=0.01)
        assert item["cost"] == pytest.approx(round(float(g["cost"]), 2), abs=0.01)
        assert item["margin"] == pytest.approx(round(float(g["margin"]), 4), abs=0.0005)
        assert item["has_recipe"] is True
        assert item["below_threshold"] is False


def test_update_milk_price_logs_history_and_recomputes_margins(client: TestClient) -> None:
    ings = client.get("/ingredients").json()
    milk = next(i for i in ings if i["code"] == "H01")
    new_pkg_price = round(milk["package_price"] * 1.20, 2)

    resp = client.put(f"/ingredients/{milk['id']}", json={"package_price": new_pkg_price})
    assert resp.status_code == 200
    body = resp.json()
    affected = body["affected_products"]
    assert len(affected) == 6

    by_code = {a["code"]: a for a in affected}
    assert by_code["U01"]["old_cost"] == 39.8
    assert by_code["U01"]["new_cost"] == pytest.approx(43.96, abs=0.01)
    assert by_code["U01"]["new_margin"] == pytest.approx(0.7582, abs=0.0005)

    # PriceHistory recorded
    hist = client.get(f"/ingredients/{milk['id']}/price-history").json()
    assert len(hist) == 1
    assert hist[0]["old_package_price"] == 980.0
    assert hist[0]["new_package_price"] == 1176.0

    # Live /products/costs reflects the updated price immediately
    costs = {c["code"]: c for c in client.get("/products/costs").json()["items"]}
    assert costs["U01"]["margin"] == pytest.approx(0.7582, abs=0.0005)


def test_threshold_filter_and_margin_warnings(client: TestClient) -> None:
    resp = client.get("/products/costs?threshold=0.80")
    assert resp.status_code == 200
    data = resp.json()
    assert data["threshold"] == 0.8
    below = {i["code"] for i in data["items"] if i["below_threshold"]}
    # U01 (0.7811), U09 (0.7756), U14 (0.7915), U15 (0.7953) are < 0.80
    assert below == {"U01", "U09", "U14", "U15"}


def test_recipe_crud_and_preview(client: TestClient) -> None:
    ings = client.get("/ingredients").json()
    milk = next(i for i in ings if i["code"] == "H01")
    coffee = next(i for i in ings if i["code"] == "H03")

    # Preview without saving
    prev = client.post(
        "/products/recipe-preview",
        json={
            "menu_price": 200.0,
            "items": [
                {"ingredient_id": coffee["id"], "net_quantity": 18},
                {"ingredient_id": milk["id"], "net_quantity": 250},
            ],
        },
    )
    assert prev.status_code == 200
    assert prev.json()["cost"] == pytest.approx(36.26, abs=0.01)

    # Create a new product and set its recipe
    created = client.post(
        "/products",
        json={"code": "U99", "name": "Test Kahve", "menu_price": 110.0, "planned_daily_sales": 2},
    )
    assert created.status_code == 201
    prod_id = created.json()["id"]

    put_rec = client.put(
        f"/products/{prod_id}/recipe",
        json={"items": [{"ingredient_id": coffee["id"], "net_quantity": 18}]},
    )
    assert put_rec.status_code == 200
    assert put_rec.json()["cost"] == pytest.approx(15.43, abs=0.01)
    assert put_rec.json()["net_price"] == 100.0
    assert put_rec.json()["margin"] == pytest.approx(0.8457, abs=0.0005)


def test_duplicate_code_and_validation_errors(client: TestClient) -> None:
    dup = client.post(
        "/ingredients",
        json={
            "code": "H01",
            "name": "Çakma Süt",
            "unit": "ml",
            "package_size": 1000,
            "package_price": 50,
            "waste_rate": 0.01,
            "lead_time_days": 1,
            "order_cost": 10,
            "shelf_life_days": 7,
        },
    )
    assert dup.status_code == 409
    assert dup.json()["detail"]["code"] == "DUPLICATE_CODE"

    bad = client.post(
        "/ingredients",
        json={
            "code": "H99",
            "name": "Hatalı",
            "unit": "ml",
            "package_size": -5,
            "package_price": 50,
            "waste_rate": 0.01,
            "lead_time_days": 1,
            "order_cost": 10,
            "shelf_life_days": 7,
        },
    )
    assert bad.status_code == 422
    assert bad.json()["detail"]["code"] == "VALIDATION"
