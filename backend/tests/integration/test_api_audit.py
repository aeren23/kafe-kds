"""Comprehensive API audit and edge-case integration tests for frontend handoff."""

import csv
from datetime import date, timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import sessionmaker
from typer.testing import CliRunner

import kds.cli as cli_mod
from kds.config import get_settings
from kds.core.scenario import ScenarioProductInput, run_price_scenario
from kds.services.demand import estimate_daily_demands


def _assert_error_envelope(resp, status_code: int, error_code: str) -> dict:
    assert resp.status_code == status_code, resp.text
    body = resp.json()
    assert "detail" in body
    detail = body["detail"]
    assert detail["code"] == error_code
    assert isinstance(detail["message"], str) and detail["message"]
    assert isinstance(detail["items"], list)
    return detail


def test_error_envelopes_for_not_found_and_validation(client: TestClient) -> None:
    _assert_error_envelope(client.get("/ingredients/99999"), 404, "NOT_FOUND")
    _assert_error_envelope(client.get("/products/99999"), 404, "NOT_FOUND")
    _assert_error_envelope(client.get("/sales/99999"), 404, "NOT_FOUND")
    _assert_error_envelope(client.get("/purchase-suggestions/99999"), 404, "NOT_FOUND")

    # Whitespace-only strings rejected after strip
    _assert_error_envelope(
        client.post(
            "/ingredients",
            json={
                "code": "   ",
                "name": "Test",
                "unit": "g",
                "package_size": 100,
                "package_price": 10,
                "waste_rate": 0,
                "lead_time_days": 1,
                "order_cost": 5,
                "shelf_life_days": 10,
            },
        ),
        422,
        "VALIDATION",
    )
    _assert_error_envelope(
        client.post(
            "/products",
            json={"code": "U90", "name": "   ", "menu_price": 100, "planned_daily_sales": 1},
        ),
        422,
        "VALIDATION",
    )


def test_invalid_enum_query_params_return_422(client: TestClient) -> None:
    _assert_error_envelope(client.get("/stock/movements?type=BOGUS"), 422, "VALIDATION")
    _assert_error_envelope(client.get("/purchase-suggestions?status=BOGUS"), 422, "VALIDATION")
    _assert_error_envelope(client.get("/stock/status?status=BOGUS"), 422, "VALIDATION")
    _assert_error_envelope(client.get("/stock/status?sort_by=BOGUS"), 422, "VALIDATION")


def test_settings_cross_field_validation_and_live_effect(client: TestClient) -> None:
    _assert_error_envelope(
        client.put("/settings", json={"abc_a": 0.96, "abc_b": 0.95}), 422, "VALIDATION"
    )
    _assert_error_envelope(
        client.put("/settings", json={"abc_a": 0.96}), 422, "VALIDATION"
    )
    _assert_error_envelope(
        client.put("/settings", json={"ma_min_days": 40, "ma_max_days": 20}),
        422,
        "VALIDATION",
    )
    _assert_error_envelope(client.put("/settings", json={"z": 0}), 422, "VALIDATION")
    _assert_error_envelope(
        client.put("/settings", json={"service_level": 1.0}), 422, "VALIDATION"
    )
    _assert_error_envelope(
        client.put("/settings", json={"critical_margin": 1.2}), 422, "VALIDATION"
    )

    ok = client.put("/settings", json={"critical_margin": 0.80, "order_policy": "eoq"})
    assert ok.status_code == 200
    assert ok.json()["critical_margin"] == 0.8
    assert ok.json()["order_policy"] == "eoq"

    dash = client.get("/dashboard").json()
    assert dash["threshold"] == 0.8
    assert dash["counts"]["margin_warnings"] == 4


def test_delete_ingredients_and_products(client: TestClient, seed_date: date) -> None:
    ings = {i["code"]: i for i in client.get("/ingredients").json()}
    prods = {p["code"]: p for p in client.get("/products").json()}

    # Referenced ingredient -> 409 INVALID_STATE
    _assert_error_envelope(client.delete(f"/ingredients/{ings['H01']['id']}"), 409, "INVALID_STATE")

    # Unused ingredient -> 204
    new_ing = client.post(
        "/ingredients",
        json={
            "code": "  H98  ",
            "name": "  Deneme Ham Madde  ",
            "unit": "g",
            "package_size": 500,
            "package_price": 100,
            "waste_rate": 0.0,
            "lead_time_days": 1,
            "order_cost": 10,
            "shelf_life_days": 30,
        },
    )
    assert new_ing.status_code == 201
    assert new_ing.json()["code"] == "H98"
    assert new_ing.json()["name"] == "Deneme Ham Madde"
    assert client.delete(f"/ingredients/{new_ing.json()['id']}").status_code == 204
    _assert_error_envelope(client.get(f"/ingredients/{new_ing.json()['id']}"), 404, "NOT_FOUND")

    # No-recipe product should have below_threshold=False in /products/costs
    new_prod = client.post(
        "/products",
        json={"code": "U98", "name": "Reçetesiz Ürün", "menu_price": 150, "planned_daily_sales": 1},
    )
    assert new_prod.status_code == 201
    np_id = new_prod.json()["id"]
    costs = {c["code"]: c for c in client.get("/products/costs").json()["items"]}
    assert costs["U98"]["has_recipe"] is False
    assert costs["U98"]["below_threshold"] is False

    # Add recipe, then verify unused product can be deleted (cascades recipe)
    client.put(
        f"/products/{np_id}/recipe",
        json={"items": [{"ingredient_id": ings["H03"]["id"], "net_quantity": 10}]},
    )
    assert client.delete(f"/products/{np_id}").status_code == 204

    # Sold product cannot be deleted -> 409 INVALID_STATE
    sale = client.post(
        "/sales",
        json={
            "sold_at": f"{seed_date.isoformat()}T09:00:00",
            "items": [{"product_code": "U01", "quantity": 1}],
        },
    )
    assert sale.status_code == 201
    _assert_error_envelope(client.delete(f"/products/{prods['U01']['id']}"), 409, "INVALID_STATE")


def test_sales_edge_cases_and_future_dated_lot_isolation(
    client: TestClient, seed_date: date
) -> None:
    ings = {i["code"]: i for i in client.get("/ingredients").json()}
    prods = {p["code"]: p for p in client.get("/products").json()}

    # Inactive product -> 422 VALIDATION
    client.put(f"/products/{prods['U02']['id']}", json={"active": False})
    _assert_error_envelope(
        client.post(
            "/sales",
            json={
                "sold_at": f"{seed_date.isoformat()}T10:00:00",
                "items": [{"product_code": "U02", "quantity": 1}],
            },
        ),
        422,
        "VALIDATION",
    )

    # Product without recipe -> 422 PRODUCT_HAS_NO_RECIPE
    norec = client.post(
        "/products",
        json={"code": "U97", "name": "Boş Ürün", "menu_price": 90, "planned_daily_sales": 0},
    ).json()
    _assert_error_envelope(
        client.post(
            "/sales",
            json={
                "sold_at": f"{seed_date.isoformat()}T10:00:00",
                "items": [{"product_id": norec["id"], "quantity": 1}],
            },
        ),
        422,
        "PRODUCT_HAS_NO_RECIPE",
    )

    # Whitespace handling on SaleItemIn.product_code
    _assert_error_envelope(
        client.post(
            "/sales",
            json={
                "sold_at": f"{seed_date.isoformat()}T11:00:00",
                "items": [{"product_code": "   ", "quantity": 1}],
            },
        ),
        422,
        "VALIDATION",
    )

    # Duplicate product lines summed (including stripped whitespace) and GET /sales/{id} works
    r = client.post(
        "/sales",
        json={
            "sold_at": f"{seed_date.isoformat()}T11:00:00",
            "items": [
                {"product_code": " U01 ", "quantity": 1},
                {"product_code": "U01", "quantity": 2},
            ],
        },
    )
    assert r.status_code == 201
    sale_id = r.json()["sale_id"]
    ded = {d["ingredient_code"]: d for d in r.json()["deductions"]}
    assert ded["H01"]["quantity"] == pytest.approx(765.31, abs=0.01)

    detail = client.get(f"/sales/{sale_id}")
    assert detail.status_code == 200
    assert detail.json()["id"] == sale_id
    assert detail.json()["total_amount"] == 600.0

    # Future-dated lot must be ignored in today's stock status and dashboard
    future_date = seed_date + timedelta(days=5)
    milk_before = {
        s["code"]: s for s in client.get(f"/stock/status?as_of={seed_date.isoformat()}").json()
    }["H01"]["on_hand"]
    rec = client.post(
        "/stock/receipts",
        json={
            "ingredient_id": ings["H01"]["id"],
            "quantity": 9999.0,
            "received_date": future_date.isoformat(),
        },
    )
    assert rec.status_code == 201
    milk_today = {
        s["code"]: s for s in client.get(f"/stock/status?as_of={seed_date.isoformat()}").json()
    }["H01"]["on_hand"]
    assert milk_today == pytest.approx(milk_before, abs=0.01)

    # Future-dated receipt for H01 must NOT prematurely expire short-lived H15 (3-day shelf life)
    h15_today = {
        s["code"]: s for s in client.get(f"/stock/status?as_of={seed_date.isoformat()}").json()
    }["H15"]["on_hand"]
    assert h15_today == pytest.approx(320.0, abs=0.01)

    milk_future = {
        s["code"]: s for s in client.get(f"/stock/status?as_of={future_date.isoformat()}").json()
    }["H01"]["on_hand"]
    assert milk_future >= 9999.0


def test_receipt_and_suggestion_workflow_guards(client: TestClient) -> None:
    ings = {i["code"]: i for i in client.get("/ingredients").json()}
    eval_resp = client.post("/purchase-suggestions/evaluate").json()
    by_code = {s["ingredient_code"]: s for s in eval_resp["created"]}
    h07 = by_code["H07"]

    # GET single suggestion
    single = client.get(f"/purchase-suggestions/{h07['id']}")
    assert single.status_code == 200
    assert single.json()["ingredient_code"] == "H07"

    # Receipt against PENDING suggestion -> 409 INVALID_STATE
    _assert_error_envelope(
        client.post(
            "/stock/receipts",
            json={
                "ingredient_id": ings["H07"]["id"],
                "quantity": 1000,
                "purchase_suggestion_id": h07["id"],
            },
        ),
        409,
        "INVALID_STATE",
    )

    # Reject H07 suggestion, then double-decision -> 409 INVALID_STATE
    rej = client.post(
        f"/purchase-suggestions/{h07['id']}/decision", json={"decision": "reject"}
    )
    assert rej.status_code == 200
    assert rej.json()["status"] == "REJECTED"
    _assert_error_envelope(
        client.post(f"/purchase-suggestions/{h07['id']}/decision", json={"decision": "approve"}),
        409,
        "INVALID_STATE",
    )

    # After reject, evaluating creates a fresh PENDING suggestion for H07
    eval2 = client.post("/purchase-suggestions/evaluate").json()
    new_h07 = next(s for s in eval2["created"] if s["ingredient_code"] == "H07")
    assert new_h07["id"] != h07["id"]

    # Approve new H07 suggestion
    app_resp = client.post(
        f"/purchase-suggestions/{new_h07['id']}/decision", json={"decision": "approve"}
    )
    assert app_resp.status_code == 200

    # Wrong ingredient linked to APPROVED suggestion -> 409 INVALID_STATE
    _assert_error_envelope(
        client.post(
            "/stock/receipts",
            json={
                "ingredient_id": ings["H01"]["id"],
                "quantity": 500,
                "purchase_suggestion_id": new_h07["id"],
            },
        ),
        409,
        "INVALID_STATE",
    )

    # Matching receipt closes the APPROVED suggestion
    ok_rec = client.post(
        "/stock/receipts",
        json={
            "ingredient_id": ings["H07"]["id"],
            "quantity": new_h07["quantity"],
            "purchase_suggestion_id": new_h07["id"],
        },
    )
    assert ok_rec.status_code == 201
    assert client.get(f"/purchase-suggestions/{new_h07['id']}").json()["status"] == "RECEIVED"


def test_filtering_sorting_unmet_price_history_dashboard_exports_and_cors(
    client: TestClient, seed_date: date
) -> None:
    ings = {i["code"]: i for i in client.get("/ingredients").json()}

    # Update milk price -> global /ingredients/price-history shows it
    client.put(
        f"/ingredients/{ings['H01']['id']}",
        json={"package_price": round(ings["H01"]["package_price"] * 1.10, 2)},
    )
    all_ph = client.get("/ingredients/price-history?limit=10")
    assert all_ph.status_code == 200
    assert len(all_ph.json()) == 1
    assert all_ph.json()[0]["ingredient_code"] == "H01"
    assert all_ph.json()[0]["ingredient_name"] == ings["H01"]["name"]

    # Stock status filter & sort
    crit = client.get(
        f"/stock/status?as_of={seed_date.isoformat()}&status=CRITICAL&sort_by=coverage_days"
    )
    assert crit.status_code == 200
    crit_rows = crit.json()
    assert len(crit_rows) == 10
    assert all(r["status"] == "CRITICAL" and "active" in r for r in crit_rows)
    covs = [r["coverage_days"] for r in crit_rows if r["coverage_days"] is not None]
    assert covs == sorted(covs)

    # Lots only_active
    lots_all = client.get("/stock/lots?only_active=true")
    assert lots_all.status_code == 200
    assert all(lot["remaining_quantity"] > 0 for lot in lots_all.json())

    # Initial dashboard snapshot (before mutations)
    dash_init = client.get(f"/dashboard?as_of={seed_date.isoformat()}").json()
    assert dash_init["counts"]["critical"] == 10
    assert dash_init["counts"]["reorder"] == 2
    assert len(dash_init["reorder_stocks"]) == 2
    assert len(dash_init["stock_alerts"]) == 12

    # WASTE adjustment returns new_suggestions (run before CSV import evaluates all reorders)
    adj = client.post(
        "/stock/adjustments",
        json={"ingredient_id": ings["H07"]["id"], "type": "WASTE", "quantity": 50.0},
    )
    assert adj.status_code == 201
    assert "new_suggestions" in adj.json()
    assert any(s["ingredient_code"] == "H07" for s in adj.json()["new_suggestions"])

    # Lenient CSV import triggers unmet demand -> GET /stock/unmet-demands
    csv_bytes = f"date,product_code,quantity\n{seed_date.isoformat()},U13,2\n".encode()
    imp = client.post(
        "/data/import/sales",
        files={"file": ("sales.csv", csv_bytes, "text/csv")},
    )
    assert imp.status_code == 200
    unmet = client.get("/stock/unmet-demands?limit=50")
    assert unmet.status_code == 200
    assert len(unmet.json()) >= 1
    assert any(u["ingredient_code"] == "H20" for u in unmet.json())

    # Dashboard expanded fields after mutations
    dash = client.get(f"/dashboard?as_of={seed_date.isoformat()}").json()
    assert dash["counts"]["today_sales_units"] == 2
    assert dash["counts"]["today_revenue"] > 0
    assert dash["counts"]["critical"] + dash["counts"]["reorder"] == len(dash["stock_alerts"])
    alert_covs = [
        a["coverage_days"] for a in dash["stock_alerts"] if a["coverage_days"] is not None
    ]
    assert alert_covs == sorted(alert_covs)

    # Scenario active field
    scen = client.post(
        "/scenarios/price-increase",
        json={"changes": [{"ingredient_id": ings["H01"]["id"], "rate": 0.20}]},
    )
    assert scen.status_code == 200
    assert all("active" in it for it in scen.json()["items"])

    # All 8 CSV exports return 200 text/csv; invalid returns 422
    datasets = [
        "stock-status",
        "product-costs",
        "abc",
        "movements",
        "sales",
        "suggestions",
        "unmet-demands",
        "price-history",
    ]
    for ds in datasets:
        resp = client.get(f"/data/export/{ds}")
        assert resp.status_code == 200, f"Export failed for {ds}"
        assert "text/csv" in resp.headers["content-type"]
    _assert_error_envelope(client.get("/data/export/nonexistent"), 422, "VALIDATION")

    # CORS preflight
    cors = client.options(
        "/dashboard",
        headers={
            "Origin": "http://localhost:5173",
            "Access-Control-Request-Method": "GET",
        },
    )
    assert cors.status_code == 200
    assert cors.headers.get("access-control-allow-origin") == "http://localhost:5173"


def test_admin_seed_forbidden_when_disabled(client: TestClient, monkeypatch) -> None:
    monkeypatch.setenv("ALLOW_ADMIN", "false")
    get_settings.cache_clear()
    try:
        _assert_error_envelope(client.post("/admin/seed", json={"reset": False}), 403, "FORBIDDEN")
    finally:
        monkeypatch.delenv("ALLOW_ADMIN", raising=False)
        get_settings.cache_clear()


def test_cli_report_scenarios_db_and_demand_as_of_and_empty_recipe_scenario(
    client: TestClient, db_engine, db_session, seed_date: date, tmp_path: Path, monkeypatch
) -> None:
    # 1. CLI `kds report scenarios --source db` handles 4-tuple return from simulate_price_increase
    factory = sessionmaker(bind=db_engine, autoflush=False, expire_on_commit=False)
    monkeypatch.setattr(cli_mod, "get_session_factory", lambda: factory)
    out_csv = tmp_path / "scenarios_db.csv"
    res = CliRunner().invoke(
        cli_mod.app, ["report", "scenarios", "--source", "db", "--out", str(out_csv)]
    )
    assert res.exit_code == 0, res.output
    with out_csv.open(newline="", encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))
    assert len(rows) == 65 * 4 * 3

    # 2. estimate_daily_demands honors as_of when sales exist 15 days in the future
    csv_lines = ["date,product_code,quantity"]
    for offset in range(15):
        csv_lines.append(f"{(seed_date + timedelta(days=offset)).isoformat()},U01,5")
    imp = client.post(
        "/data/import/sales",
        files={"file": ("future_sales.csv", "\n".join(csv_lines).encode(), "text/csv")},
    )
    assert imp.status_code == 200

    est_today = estimate_daily_demands(db_session, as_of=seed_date)
    assert all(e.source == "planned" for e in est_today.values())
    est_future = estimate_daily_demands(db_session, as_of=seed_date + timedelta(days=14))
    assert all(e.source == "moving_average" for e in est_future.values())

    # 3. run_price_scenario does not flag empty-recipe products as below_threshold
    empty_summary = run_price_scenario(
        products=[ScenarioProductInput(code="UEMPTY", name="Boş", menu_price=100.0, lines=[])],
        changes={"H01": 0.20},
        vat_rate=0.10,
        critical_margin=0.99,
    )
    assert empty_summary.results[0].below_threshold is False
