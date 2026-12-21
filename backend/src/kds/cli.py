"""Typer CLI for Kafe KDS."""

from __future__ import annotations

import csv
import json
from datetime import date
from pathlib import Path

import typer

from kds.api.main import create_app
from kds.core.formulas import gross_qty
from kds.core.scenario import ScenarioProductInput, ScenarioRecipeLine, run_price_scenario
from kds.data.dataset import load_seed_dataset
from kds.db.session import get_session_factory
from kds.services.analysis import simulate_price_increase
from kds.services.seeding import seed_database
from kds.sim.demand import write_demand_bundle
from kds.sim.experiments import analyze_run_dir, run_experiments

app = typer.Typer(help="Kafe KDS yönetim, raporlama ve simülasyon komutları.")
report_app = typer.Typer(help="Analiz ve senaryo raporlama komutları.")
sim_app = typer.Typer(help="Sentetik talep, simülasyon ve istatistiksel analiz komutları.")
app.add_typer(report_app, name="report")
app.add_typer(sim_app, name="sim")


@app.command()
def seed(
    reset: bool = typer.Option(False, "--reset", help="Mevcut tüm veriyi silip yeniden yükler."),
    seed_date: str | None = typer.Option(
        None, "--date", help="Başlangıç stok partileri için teslim tarihi (YYYY-MM-DD)."
    ),
) -> None:
    """Örnek kafe veri kümesini veritabanına yükler."""
    parsed_date = date.fromisoformat(seed_date) if seed_date else None
    session = get_session_factory()()
    try:
        res = seed_database(session, reset=reset, seed_date=parsed_date)
        typer.echo(
            f"seed={'ok' if res.seeded else 'skipped'} "
            f"ingredients={res.ingredients_count} products={res.products_count} "
            f"recipes={res.recipe_items_count} lots={res.lots_count}"
        )
    finally:
        session.close()


@app.command("export-openapi")
def export_openapi(
    out: Path = typer.Option(Path("../docs/openapi.json"), "--out", help="Çıktı JSON yolu."),
) -> None:
    """OpenAPI şemasını JSON dosyası olarak dışa aktarır."""
    fastapi_app = create_app()
    schema = fastapi_app.openapi()
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(schema, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    typer.echo(f"OpenAPI exported to {out}")


@report_app.command("scenarios")
def report_scenarios(
    out: Path = typer.Option(
        Path("../docs/scenarios_report.csv"), "--out", help="Çıktı CSV dosyası yolu."
    ),
    source: str = typer.Option("dataset", "--source", help="Veri kaynağı: dataset veya db."),
) -> None:
    """Tüm ham maddeler için {0.10, 0.20, 0.30, 0.50} × eşikler {0.60, 0.75, 0.80} zam raporu."""
    rates = (0.10, 0.20, 0.30, 0.50)
    thresholds = (0.60, 0.75, 0.80)

    out.parent.mkdir(parents=True, exist_ok=True)
    rows_written = 0

    with out.open("w", newline="", encoding="utf-8-sig") as f:
        writer = csv.writer(f)
        writer.writerow(
            [
                "ingredient_code",
                "ingredient_name",
                "rate",
                "threshold",
                "product_code",
                "product_name",
                "current_cost",
                "new_cost",
                "current_margin",
                "new_margin",
                "change_pp",
                "below_threshold",
                "breakeven_increase",
                "affected_count",
                "below_count",
            ]
        )

        if source == "db":
            from sqlalchemy import select

            from kds.db.models import Ingredient

            session = get_session_factory()()
            try:
                ings = session.scalars(select(Ingredient).order_by(Ingredient.code)).all()
                for ing in ings:
                    for rate in rates:
                        for thr in thresholds:
                            _t, _sel, summary, _active = simulate_price_increase(
                                session, changes=[(ing.id, rate)], threshold=thr
                            )
                            for res in summary.results:
                                if not res.affected:
                                    continue
                                brk = res.breakeven_increases.get(ing.code)
                                writer.writerow(
                                    [
                                        ing.code,
                                        ing.name,
                                        f"{rate:.2f}",
                                        f"{thr:.2f}",
                                        res.code,
                                        res.name,
                                        round(res.current_cost, 2),
                                        round(res.new_cost, 2),
                                        round(res.current_margin, 4),
                                        round(res.new_margin, 4),
                                        round(res.change_pp, 2),
                                        res.below_threshold,
                                        round(brk, 4) if brk is not None else "",
                                        summary.affected_count,
                                        summary.below_count,
                                    ]
                                )
                                rows_written += 1
            finally:
                session.close()
        elif source == "dataset":
            ds = load_seed_dataset()
            ing_by_code = {i.code: i for i in ds.ingredients}
            scenario_products = [
                ScenarioProductInput(
                    code=prod.code,
                    name=prod.name,
                    menu_price=prod.menu_price,
                    lines=[
                        ScenarioRecipeLine(
                            ingredient_code=r.ingredient_code,
                            gross_quantity=gross_qty(
                                r.net_quantity, ing_by_code[r.ingredient_code].waste_rate
                            ),
                            unit_price=ing_by_code[r.ingredient_code].unit_price,
                        )
                        for r in ds.recipe_items
                        if r.product_code == prod.code
                    ],
                )
                for prod in ds.products
            ]
            for ing in ds.ingredients:
                for rate in rates:
                    for thr in thresholds:
                        summary = run_price_scenario(
                            products=scenario_products,
                            changes={ing.code: rate},
                            vat_rate=ds.parameters.vat_rate,
                            critical_margin=thr,
                        )
                        for res in summary.results:
                            if not res.affected:
                                continue
                            brk = res.breakeven_increases.get(ing.code)
                            writer.writerow(
                                [
                                    ing.code,
                                    ing.name,
                                    f"{rate:.2f}",
                                    f"{thr:.2f}",
                                    res.code,
                                    res.name,
                                    round(res.current_cost, 2),
                                    round(res.new_cost, 2),
                                    round(res.current_margin, 4),
                                    round(res.new_margin, 4),
                                    round(res.change_pp, 2),
                                    res.below_threshold,
                                    round(brk, 4) if brk is not None else "",
                                    summary.affected_count,
                                    summary.below_count,
                                ]
                            )
                            rows_written += 1
        else:
            raise typer.BadParameter("source yalnızca 'dataset' veya 'db' olabilir.")

    typer.echo(f"Scenarios report written to {out} ({rows_written} rows)")


@sim_app.command("generate")
def sim_generate(
    out: Path = typer.Option(Path("sim_output/demand"), "--out", help="Çıktı klasörü."),
) -> None:
    """30 tekrarlı sentetik Poisson talep CSV dosyalarını ve manifest.json üretir."""
    manifest = write_demand_bundle(out)
    typer.echo(f"Demand bundle written to {manifest}")


@sim_app.command("run")
def sim_run(
    scenario: str = typer.Option("base", "--scenario", help="Senaryo adı: base, all veya tek ad."),
    out: Path = typer.Option(Path("sim_output/run"), "--out", help="Çıktı klasörü."),
) -> None:
    """Belirtilen simülasyon senaryo(lar)ını çalıştırır ve istatistiksel özet üretir."""
    run_dir = run_experiments(scenario=scenario, out_dir=out)
    typer.echo(f"Simulation completed in {run_dir}")


@sim_app.command("analyze")
def sim_analyze(
    run_dir: Path = typer.Argument(..., help="results_long.csv içeren simülasyon klasörü."),
) -> None:
    """Mevcut simülasyon sonuçları üzerinde Wilcoxon ve bootstrap testlerini yeniden çalıştırır."""
    summary = analyze_run_dir(run_dir)
    typer.echo(f"Analysis summary written to {summary}")


if __name__ == "__main__":
    app()
