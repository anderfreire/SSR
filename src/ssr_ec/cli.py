"""Typer CLI entrypoint for SSR-EC."""

import typer

from ssr_ec.etl.gold import run_gold_pipeline
from ssr_ec.etl.silver import run_silver_pipeline
from ssr_ec.simulation.runner import run_simulation

app = typer.Typer(help="SSR-EC: Motor de Simulación de Mercado Sintético para Ecuador.")


@app.command()
def build_warehouse() -> None:
    """Run Bronze -> Silver -> Gold ETL pipelines."""
    silver = run_silver_pipeline()
    typer.echo(f"Silver OK: {silver}")
    gold = run_gold_pipeline()
    typer.echo(f"Gold OK: {gold}")


@app.command()
def simulate(
    concept: str = typer.Option(..., help="Concepto de producto, servicio o precio a evaluar."),
    n: int = typer.Option(50, help="Cantidad de mini-agentes a muestrear."),
    canton: str | None = typer.Option(None, help="Código DPA 4 dígitos (ej. 1701 Quito)."),
    dry_run: bool = typer.Option(False, help="Solo estima tokens y TVD sin llamar al LLM."),
) -> None:
    """Run an SSR market simulation over stratified Ecuadorian personas."""
    summary = run_simulation(concept=concept, n=n, canton_id=canton, dry_run=dry_run)
    rep = summary.sample_report
    typer.echo(
        f"Muestra: n={rep.sample_size} | TVD(sexo={rep.tvd_sexo:.3f}, "
        f"edad={rep.tvd_grupo_edad:.3f}, pres={rep.tvd_presupuesto:.3f})"
    )
    typer.echo(f"Tokens estimados (input): {summary.estimated_prompt_tokens}")
    if summary.dry_run:
        typer.echo("Dry-run completado (0 llamadas LLM).")
        return
    pmf_str = ", ".join(f"{k + 1}:{v:.1%}" for k, v in enumerate(summary.likert_pmf))
    typer.echo(f"Rating esperado E[X]: {summary.expected_mean:.3f} | PMF: [{pmf_str}]")
    typer.echo(
        f"API calls: {summary.api_calls} | Cache hits: {summary.cache_hits} | "
        f"Tokens reales: {summary.actual_total_tokens}"
    )


if __name__ == "__main__":
    app()
