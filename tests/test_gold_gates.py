"""Integration tests verifying Gold Parquet + DuckDB + sampling on real data."""

import polars as pl
import pytest

from ssr_ec.config import settings
from ssr_ec.etl.gold import run_gold_pipeline
from ssr_ec.sampling.stratified import sample_personas


@pytest.mark.integration
def test_gold_pipeline_and_quito_sampling() -> None:
    if not (settings.data_silver_dir / "enemdu_personas.parquet").exists():
        pytest.skip("Silver parquet tables not present")

    metrics = run_gold_pipeline()
    assert metrics["gold_personas_rows"] > 20_000
    assert metrics["canton_metrics_rows"] >= 220

    gold = pl.read_parquet(settings.data_gold_dir / "gold_personas.parquet")
    sampled, report = sample_personas(gold, n=300, canton_id="1701", seed=42)
    assert sampled.height == 300
    assert report.tvd_sexo < 0.08
    assert report.tvd_grupo_edad < 0.08
    assert report.tvd_presupuesto < 0.08
