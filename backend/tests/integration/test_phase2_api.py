"""Integration tests for Phase 2 API (G6-G12)."""

import time as pytime
from datetime import date, timedelta

import pytest
from fastapi.testclient import TestClient

DEFAULT_SEED_DATE = date(2026, 12, 14)


def test_ek_a4_sale_deduction_and_reorder_suggestion(client: TestClient) -> None:
    resp = client.post(
        "/sales",
        json={
            "sold_at": f"{DEFAULT_SEED_DATE.isoformat()}T10:00:00",
            "items": [{"product_code": "U01", "quantity": 3}],
        },
    )
    assert resp.status_code == 201
    body = resp.json()
    assert body["total_amount"] == 600.0

    ded_by_code = {d["ingredient_code"]: d for d in body["deductions"]}
    assert ded_by_code["H01"]["quantity"] == pytest.approx(765.31, abs=0.01)

    sugs = {s["ingredient_code"]: s for s in body["new_suggestions"]}
    assert "H01" in sugs
    assert sugs["H01"]["quantity"] == pytest.approx(154115.55, abs=0.02)
    assert sugs["H01"]["status"] == "PENDING"

    # Second sale should NOT create a duplicate open suggestion for H01
    resp2 = client.post(
        "/sales",
        json={
            "sold_at": f"{DEFAULT_SEED_DATE.isoformat()}T11:00:00",
            "items": [{"product_code": "U01", "quantity": 1}],
        },
    )
    assert resp2.status_code == 201
    sugs2 = {s["ingredient_code"]: s for s in resp2.json()["new_suggestions"]}
    assert "H01" not in sugs2


def test_insufficient_stock_rolls_back_entire_sale(client: TestClient) -> None:
    before_status = {s["code"]: s["on_hand"] for s in client.get("/stock/status").json()}
    before_sales = client.get("/sales").json()
    assert len(before_sales) == 0

    # U13 needs ~83.33 g H20 (tost ekmeği), but initial stock is only 15 g.
    resp = client.post(
        "/sales",
        json={
            "sold_at": f"{DEFAULT_SEED_DATE.isoformat()}T10:30:00",
            "items": [
                {"product_code": "U01", "quantity": 2},
                {"product_code": "U13", "quantity": 1},
            ],
        },
    )
    assert resp.status_code == 409
    detail = resp.json()["detail"]
    assert detail["code"] == "INSUFFICIENT_STOCK"
    missing_codes = {i["ingredient_code"] for i in detail["items"]}
    assert "H20" in missing_codes

    # Verify full rollback: no sales, no milk deduction
    after_status = {s["code"]: s["on_hand"] for s in client.get("/stock/status").json()}
    assert after_status == before_status
    assert len(client.get("/sales").json()) == 0


def test_fifo_consumption_and_spoilage_expiry(client: TestClient) -> None:
    ings = {i["code"]: i for i in client.get("/ingredients").json()}
    milk_id = ings["H01"]["id"]

    # Add a newer lot of milk (received 1 day after seed)
    r_rec = client.post(
        "/stock/receipts",
        json={
            "ingredient_id": milk_id,
            "quantity": 5000.0,
            "received_date": (DEFAULT_SEED_DATE + timedelta(days=1)).isoformat(),
        },
    )
    assert r_rec.status_code == 201

    # Sell 3 lattes on seed_date + 1 -> should deduct 765.31 exclusively from the older seed lot
    r_sale = client.post(
        "/sales",
        json={
            "sold_at": f"{(DEFAULT_SEED_DATE + timedelta(days=1)).isoformat()}T12:00:00",
            "items": [{"product_code": "U01", "quantity": 3}],
        },
    )
    assert r_sale.status_code == 201

    lots = [
        lot
        for lot in client.get(f"/stock/lots?ingredient_id={milk_id}").json()
        if lot["remaining_quantity"] > 0
    ]
    assert len(lots) == 2
    assert lots[0]["received_date"] == DEFAULT_SEED_DATE.isoformat()
    assert lots[0]["remaining_quantity"] == pytest.approx(16500.0 - 765.31, abs=0.02)
    assert lots[1]["remaining_quantity"] == 5000.0

    # Cream (H15) has shelf_life_days = 3. At seed_date + 3, seed lot expires as SPOILAGE.
    exp_date = DEFAULT_SEED_DATE + timedelta(days=3)
    exp_resp = client.post("/stock/expire", json={"as_of": exp_date.isoformat()})
    assert exp_resp.status_code == 200
    expired_codes = {e["ingredient_code"] for e in exp_resp.json()["expired_lots"]}
    assert "H15" in expired_codes

    cream_id = ings["H15"]["id"]
    movs = client.get(f"/stock/movements?ingredient_id={cream_id}&type=SPOILAGE").json()
    assert len(movs) == 1
    assert movs[0]["quantity"] == -320.0


def test_suggestion_approve_updates_ip_and_receipt_closes_it(client: TestClient) -> None:
    # Trigger all reorder evaluations -> H07, H13, plus critical ones below ROP
    eval_resp = client.post("/purchase-suggestions/evaluate")
    assert eval_resp.status_code == 200
    created = {s["ingredient_code"]: s for s in eval_resp.json()["created"]}
    assert "H07" in created  # Toz şeker (on_hand=1100 <= ROP=1372.57)
    sugar_sug = created["H07"]

    # Approve H07 suggestion
    dec = client.post(
        f"/purchase-suggestions/{sugar_sug['id']}/decision",
        json={"decision": "approve"},
    )
    assert dec.status_code == 200
    assert dec.json()["status"] == "APPROVED"
    assert dec.json()["expected_delivery"] is not None

    # Now IP for H07 includes on_order, so status flips from REORDER to OK
    status_map = {s["code"]: s for s in client.get("/stock/status").json()}
    assert status_map["H07"]["on_order"] == sugar_sug["quantity"]
    assert status_map["H07"]["ip"] > status_map["H07"]["rop"]
    assert status_map["H07"]["status"] == "OK"

    # Receiving stock for H07 automatically closes the APPROVED suggestion
    ings = {i["code"]: i for i in client.get("/ingredients").json()}
    rec = client.post(
        "/stock/receipts",
        json={
            "ingredient_id": ings["H07"]["id"],
            "quantity": sugar_sug["quantity"],
        },
    )
    assert rec.status_code == 201
    assert rec.json()["purchase_suggestion_id"] == sugar_sug["id"]

    received_list = client.get("/purchase-suggestions?status=RECEIVED").json()
    assert any(s["id"] == sugar_sug["id"] for s in received_list)


def test_waste_and_count_adjustments(client: TestClient) -> None:
    ings = {i["code"]: i for i in client.get("/ingredients").json()}
    tea_id = ings["H05"]["id"]  # initial stock 180

    # Excessive waste -> 409
    bad = client.post(
        "/stock/adjustments",
        json={"ingredient_id": tea_id, "type": "WASTE", "quantity": 500.0},
    )
    assert bad.status_code == 409

    # Valid waste
    ok = client.post(
        "/stock/adjustments",
        json={"ingredient_id": tea_id, "type": "WASTE", "quantity": 30.0, "note": "Döküldü"},
    )
    assert ok.status_code == 201
    assert ok.json()["delta_quantity"] == -30.0

    # Physical count higher than remaining (150 -> 200) creates positive delta lot
    cnt = client.post(
        "/stock/adjustments",
        json={"ingredient_id": tea_id, "type": "COUNT", "counted_quantity": 200.0},
    )
    assert cnt.status_code == 201
    assert cnt.json()["delta_quantity"] == pytest.approx(50.0, abs=0.01)

    status_map = {s["code"]: s for s in client.get("/stock/status").json()}
    assert status_map["H05"]["on_hand"] == pytest.approx(200.0, abs=0.01)


def test_demand_switches_to_moving_average_after_14_days_and_import_lenient(
    client: TestClient,
) -> None:
    # Import 15 days of synthetic sales (including heavy U13 toast demand to force unmet H20)
    lines = ["date,product_code,quantity"]
    for offset in range(15):
        d = (DEFAULT_SEED_DATE + timedelta(days=offset)).isoformat()
        lines.append(f"{d},U01,10")
        if offset == 0:
            lines.append(f"{d},U13,2")  # needs ~166.67g H20, only 15g available -> unmet!
    csv_bytes = "\n".join(lines).encode("utf-8")

    imp = client.post(
        "/data/import/sales",
        files={"file": ("sales.csv", csv_bytes, "text/csv")},
    )
    assert imp.status_code == 200
    body = imp.json()
    assert body["sales_created"] == 16
    assert body["unmet_records_count"] >= 1
    assert "H20" in body["unmet_by_ingredient"]

    # Check stock status switched to moving_average at as_of=DEFAULT_SEED_DATE+14
    as_of_d = (DEFAULT_SEED_DATE + timedelta(days=14)).isoformat()
    status_map = {
        s["code"]: s for s in client.get(f"/stock/status?as_of={as_of_d}").json()
    }
    assert status_map["H01"]["d_bar_source"] == "moving_average"
    # 10 lattes/day * 15 days * 255.1020 ml / 15 days = 2551.02 ml/day
    assert status_map["H01"]["d_bar"] == pytest.approx(2551.02, abs=0.1)

    # Export CSV check
    exp = client.get("/data/export/stock-status")
    assert exp.status_code == 200
    assert "text/csv" in exp.headers["content-type"]
    assert "H01" in exp.text


def test_dashboard_initial_critical_count(client: TestClient) -> None:
    dash = client.get(f"/dashboard?as_of={DEFAULT_SEED_DATE.isoformat()}")
    assert dash.status_code == 200
    data = dash.json()
    assert data["counts"]["critical"] == 10
    assert data["counts"]["margin_warnings"] == 0
    # Expiring within 2 days: none on seed_date (shortest E=3 -> expiry = seed + 3)
    # At seed_date + 1, cream expires in 2 days
    dash_next = client.get(
        f"/dashboard?as_of={(DEFAULT_SEED_DATE + timedelta(days=1)).isoformat()}"
    )
    assert dash_next.status_code == 200
    expiring_codes = {e["ingredient_code"] for e in dash_next.json()["expiring_lots"]}
    assert "H15" in expiring_codes


@pytest.mark.perf
def test_perf_10_item_sale_under_1s(client: TestClient) -> None:
    # Replenish stocks so a 10-item basket succeeds cleanly
    ings = client.get("/ingredients").json()
    for ing in ings:
        client.post(
            "/stock/receipts",
            json={
                "ingredient_id": ing["id"],
                "quantity": 100000.0,
                "received_date": DEFAULT_SEED_DATE.isoformat(),
            },
        )

    basket = [{"product_code": f"U{idx:02d}", "quantity": 1} for idx in range(1, 11)]
    t0 = pytime.perf_counter()
    resp = client.post(
        "/sales",
        json={"sold_at": f"{date.today().isoformat()}T14:00:00", "items": basket},
    )
    elapsed = pytime.perf_counter() - t0
    assert resp.status_code == 201
    assert elapsed < 1.0, f"10-item sale took {elapsed:.3f}s (>= 1.0s)"
