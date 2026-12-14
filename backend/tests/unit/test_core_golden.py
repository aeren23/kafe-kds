"""Parametrized tests against all 24 ingredient and 15 product golden rows."""

import csv
from pathlib import Path

import pytest

from kds.core import (
    AbcInput,
    classify_abc,
    coverage_days,
    daily_demand,
    determine_stock_status,
    eoq,
    eoq_capped,
    gross_qty,
    inventory_position,
    margin,
    net_price,
    product_cost,
    rop,
    safety_stock,
    sigma,
)
from kds.data import load_seed_dataset

FIXTURE_DIR = Path(__file__).resolve().parents[1] / "fixtures"


def _load_golden_products() -> list[dict[str, str]]:
    with (FIXTURE_DIR / "golden_products.csv").open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def _load_golden_ingredients() -> list[dict[str, str]]:
    with (FIXTURE_DIR / "golden_ingredients.csv").open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


@pytest.mark.parametrize("row", _load_golden_products(), ids=lambda r: r["code"])
def test_golden_product_cost_and_margin(row: dict[str, str]) -> None:
    ds = load_seed_dataset()
    ing_by_code = {i.code: i for i in ds.ingredients}
    prod = next(p for p in ds.products if p.code == row["code"])
    lines = [r for r in ds.recipe_items if r.product_code == prod.code]

    p_net = net_price(prod.menu_price, ds.parameters.vat_rate)
    c_val = product_cost(
        (
            gross_qty(r.net_quantity, ing_by_code[r.ingredient_code].waste_rate),
            ing_by_code[r.ingredient_code].unit_price,
        )
        for r in lines
    )
    m_val = margin(p_net, c_val)

    assert p_net == pytest.approx(float(row["net_price"]), abs=1e-6)
    assert c_val == pytest.approx(float(row["cost"]), abs=1e-6)
    assert m_val == pytest.approx(float(row["margin"]), abs=1e-6)


def test_golden_all_ingredients_inventory_and_abc() -> None:
    ds = load_seed_dataset()
    p = ds.parameters
    prod_by_code = {pr.code: pr for pr in ds.products}
    golden = {r["code"]: r for r in _load_golden_ingredients()}

    computed = {}
    abc_inputs = []
    capped_codes = set()
    critical_codes = set()
    reorder_codes = set()

    for ing in ds.ingredients:
        lines = [r for r in ds.recipe_items if r.ingredient_code == ing.code]
        d_bar = daily_demand(
            (
                prod_by_code[r.product_code].planned_daily_sales,
                gross_qty(r.net_quantity, ing.waste_rate),
            )
            for r in lines
        )
        sig = sigma(p.cv, d_bar)
        ss = safety_stock(p.z, sig, ing.lead_time_days)
        rop_val = rop(d_bar, ing.lead_time_days, ss)
        d_annual = d_bar * p.days_per_year
        q_star = eoq(d_bar, ing.order_cost, p.holding_rate, ing.unit_price, p.days_per_year)
        q_cap, is_capped = eoq_capped(q_star, d_bar, ing.shelf_life_days)
        cov = coverage_days(ing.initial_stock, d_bar)
        ip = inventory_position(ing.initial_stock, 0.0)
        status = determine_stock_status(ing.initial_stock, ip, d_bar, ing.lead_time_days, rop_val)

        if is_capped:
            capped_codes.add(ing.code)
        if status == "CRITICAL":
            critical_codes.add(ing.code)
        elif status == "REORDER":
            reorder_codes.add(ing.code)

        computed[ing.code] = (d_bar, sig, ss, rop_val, d_annual, q_star, q_cap, cov, status)
        abc_inputs.append(
            AbcInput(code=ing.code, annual_demand=d_annual, unit_price=ing.unit_price)
        )

    abc_map = {
        r.code: r for r in classify_abc(abc_inputs, abc_a=p.abc_a, abc_b=p.abc_b)
    }

    for code, g in golden.items():
        d_bar, sig, ss, rop_val, d_annual, q_star, q_cap, cov, status = computed[code]
        assert d_bar == pytest.approx(float(g["d_bar"]), rel=1e-6)
        assert sig == pytest.approx(float(g["sigma"]), rel=1e-6)
        assert ss == pytest.approx(float(g["ss"]), rel=1e-6)
        assert rop_val == pytest.approx(float(g["rop"]), rel=1e-6)
        assert d_annual == pytest.approx(float(g["annual_demand"]), rel=1e-6)
        assert q_star == pytest.approx(float(g["eoq"]), rel=1e-6)
        assert q_cap == pytest.approx(float(g["eoq_capped"]), rel=1e-6)
        assert cov == pytest.approx(float(g["coverage_days"]), rel=1e-6)
        assert status == g["status"]

        abc = abc_map[code]
        assert abc.annual_value == pytest.approx(float(g["annual_value"]), rel=1e-6)
        assert abc.share == pytest.approx(float(g["share"]), rel=1e-6)
        assert abc.cumulative_share_incl == pytest.approx(
            float(g["cumulative_share_incl"]), rel=1e-6
        )
        assert abc.abc_class == g["abc_class"]

    assert capped_codes == {"H06", "H08", "H09", "H10", "H14", "H15", "H20", "H21", "H22"}
    assert critical_codes == {
        "H01",
        "H03",
        "H06",
        "H10",
        "H12",
        "H14",
        "H15",
        "H18",
        "H20",
        "H24",
    }
    assert reorder_codes == {"H07", "H13"}
