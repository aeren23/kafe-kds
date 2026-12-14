"""Typer CLI for Kafe KDS."""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path

import typer

from kds.api.main import create_app
from kds.db.session import get_session_factory
from kds.services.seeding import seed_database

app = typer.Typer(help="Kafe KDS yönetim ve simülasyon komutları.")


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


if __name__ == "__main__":
    app()
