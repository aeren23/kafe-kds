"""Unit tests verifying core mathematical equations against Thesis Ek A and Ek 1."""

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
    order_up_to,
    product_cost,
    rop,
    run_price_scenario,
    safety_stock,
    sigma,
)
from kds.core.scenario import ScenarioProductInput, ScenarioRecipeLine
from kds.data import load_seed_dataset


def test_ek_a1_latte_cost_and_margin() -> None:
    ds = load_seed_dataset()
    ing_by_code = {i.code: i for i in ds.ingredients}
    latte_prod = next(p for p in ds.products if p.code == "U01")
    latte_lines = [r for r in ds.recipe_items if r.product_code == "U01"]

    gross_map = {}
    for line in latte_lines:
        ing = ing_by_code[line.ingredient_code]
        gross_map[ing.code] = gross_qty(line.net_quantity, ing.waste_rate)

    assert gross_map["H03"] == pytest.approx(18.3673, abs=0.005)
    assert gross_map["H01"] == pytest.approx(255.1020, abs=0.005)
    assert gross_map["H24"] == pytest.approx(1.0101, abs=0.005)

    c_latte = product_cost(
        (gross_map[code], ing_by_code[code].unit_price) for code in gross_map
    )
    assert c_latte == pytest.approx(39.7973, abs=0.005)
    assert round(c_latte, 2) == 39.80

    p_latte = net_price(latte_prod.menu_price, ds.parameters.vat_rate)
    assert p_latte == pytest.approx(181.8182, abs=0.005)
    assert round(p_latte, 2) == 181.82

    m_latte = margin(p_latte, c_latte)
    assert m_latte == pytest.approx(0.7811, abs=0.0005)

    # 3 latte milk deduction (Ek A.4)
    assert 3 * gross_map["H01"] == pytest.approx(765.31, abs=0.005)


def test_ek_a2_milk_rop_and_eoq() -> None:
    ds = load_seed_dataset()
    p = ds.parameters
    ing_by_code = {i.code: i for i in ds.ingredients}
    prod_by_code = {pr.code: pr for pr in ds.products}
    milk = ing_by_code["H01"]

    milk_lines = [r for r in ds.recipe_items if r.ingredient_code == "H01"]
    d_bar = daily_demand(
        (
            prod_by_code[r.product_code].planned_daily_sales,
            gross_qty(r.net_quantity, milk.waste_rate),
        )
        for r in milk_lines
    )
    assert d_bar == pytest.approx(8857.1429, abs=0.005)

    sig = sigma(p.cv, d_bar)
    assert sig == pytest.approx(2214.2857, abs=0.005)

    ss = safety_stock(p.z, sig, milk.lead_time_days)
    assert ss == pytest.approx(5166.9303, abs=0.005)

    rop_val = rop(d_bar, milk.lead_time_days, ss)
    assert rop_val == pytest.approx(22881.2160, abs=0.005)

    holding_cost = p.holding_rate * milk.unit_price
    assert holding_cost == pytest.approx(0.0163333, abs=1e-5)

    q_star = eoq(d_bar, milk.order_cost, p.holding_rate, milk.unit_price, p.days_per_year)
    assert q_star == pytest.approx(154115.5524, abs=0.01)

    q_cap, capped = eoq_capped(q_star, d_bar, milk.shelf_life_days)
    assert capped is False
    assert q_cap == pytest.approx(154115.5524, abs=0.01)

    # Ek A.4 status & coverage
    cov = coverage_days(milk.initial_stock, d_bar)
    assert cov == pytest.approx(1.8629, abs=0.005)
    ip = inventory_position(milk.initial_stock, 0.0)
    status = determine_stock_status(milk.initial_stock, ip, d_bar, milk.lead_time_days, rop_val)
    assert status == "CRITICAL"

    # Ek A.6 P3 order-up-to level
    y_milk = order_up_to(d_bar, p.review_period_days, milk.lead_time_days, p.z, sig)
    assert y_milk == pytest.approx(90675.00, abs=0.05)
    ss_p3 = p.z * sig * ((p.review_period_days + milk.lead_time_days) ** 0.5)
    assert ss_p3 / ss == pytest.approx(2.12, abs=0.005)


def test_ek_a3_cream_shelf_life_cap() -> None:
    ds = load_seed_dataset()
    p = ds.parameters
    ing_by_code = {i.code: i for i in ds.ingredients}
    prod_by_code = {pr.code: pr for pr in ds.products}
    cream = ing_by_code["H15"]

    cream_lines = [r for r in ds.recipe_items if r.ingredient_code == "H15"]
    d_bar = daily_demand(
        (
            prod_by_code[r.product_code].planned_daily_sales,
            gross_qty(r.net_quantity, cream.waste_rate),
        )
        for r in cream_lines
    )
    assert d_bar == pytest.approx(180.4124, abs=0.005)

    q_star = eoq(d_bar, cream.order_cost, p.holding_rate, cream.unit_price, p.days_per_year)
    assert q_star == pytest.approx(15714.31, abs=0.02)

    q_cap, capped = eoq_capped(q_star, d_bar, cream.shelf_life_days)
    assert capped is True
    assert q_cap == pytest.approx(541.24, abs=0.005)


def test_ek_a5_milk_price_increase_scenario() -> None:
    ds = load_seed_dataset()
    p = ds.parameters
    ing_by_code = {i.code: i for i in ds.ingredients}

    scenario_products = []
    for prod in ds.products:
        lines = [
            ScenarioRecipeLine(
                ingredient_code=r.ingredient_code,
                gross_quantity=gross_qty(
                    r.net_quantity, ing_by_code[r.ingredient_code].waste_rate
                ),
                unit_price=ing_by_code[r.ingredient_code].unit_price,
            )
            for r in ds.recipe_items
            if r.product_code == prod.code
        ]
        scenario_products.append(
            ScenarioProductInput(
                code=prod.code,
                name=prod.name,
                menu_price=prod.menu_price,
                lines=lines,
            )
        )

    summary = run_price_scenario(
        products=scenario_products,
        changes={"H01": 0.20},
        vat_rate=p.vat_rate,
        critical_margin=p.critical_margin,
    )
    assert summary.affected_count == 6
    assert summary.below_count == 0

    by_code = {r.code: r for r in summary.results}
    assert by_code["U01"].new_cost == pytest.approx(43.9639, abs=0.005)
    assert by_code["U01"].new_margin == pytest.approx(0.7582, abs=0.0005)
    assert by_code["U01"].breakeven_increases["H01"] == pytest.approx(1.5806, abs=0.005)

    assert by_code["U02"].new_margin == pytest.approx(0.8132, abs=0.0005)
    assert by_code["U07"].new_margin == pytest.approx(0.8221, abs=0.0005)
    assert by_code["U08"].new_margin == pytest.approx(0.8070, abs=0.0005)
    assert by_code["U09"].new_margin == pytest.approx(0.7581, abs=0.0005)
    assert by_code["U10"].new_margin == pytest.approx(0.7889, abs=0.0005)


def test_ek_a6_abc_classification_counts() -> None:
    ds = load_seed_dataset()
    p = ds.parameters
    prod_by_code = {pr.code: pr for pr in ds.products}

    abc_inputs = []
    for ing in ds.ingredients:
        lines = [r for r in ds.recipe_items if r.ingredient_code == ing.code]
        d_bar = daily_demand(
            (
                prod_by_code[r.product_code].planned_daily_sales,
                gross_qty(r.net_quantity, ing.waste_rate),
            )
            for r in lines
        )
        abc_inputs.append(
            AbcInput(
                code=ing.code,
                annual_demand=d_bar * p.days_per_year,
                unit_price=ing.unit_price,
            )
        )

    abc_res = classify_abc(abc_inputs, abc_a=p.abc_a, abc_b=p.abc_b)
    by_code = {r.code: r for r in abc_res}

    assert by_code["H01"].annual_value == pytest.approx(264016.67, abs=0.05)
    assert by_code["H01"].share == pytest.approx(0.2156, abs=0.0005)
    assert by_code["H01"].previous_cumulative_share == pytest.approx(0.2575, abs=0.0005)
    assert by_code["H01"].abc_class == "A"

    a_codes = {r.code for r in abc_res if r.abc_class == "A"}
    b_codes = {r.code for r in abc_res if r.abc_class == "B"}
    c_codes = {r.code for r in abc_res if r.abc_class == "C"}
    assert len(a_codes) == 7
    assert len(b_codes) == 7
    assert len(c_codes) == 10
    assert a_codes == {"H03", "H01", "H24", "H12", "H18", "H23", "H17"}
