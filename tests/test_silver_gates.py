"""Integration tests verifying Silver Parquet Data Quality Gates."""

import pytest

from ssr_ec.config import settings
from ssr_ec.etl.silver import run_silver_pipeline


@pytest.mark.integration
def test_silver_pipeline_quality_gates() -> None:
    if not (settings.data_raw_dir / "inec" / "enemdu_2026_05_csv.zip").exists():
        pytest.skip("Raw datasets not present in environment")

    metrics = run_silver_pipeline()
    assert metrics["enemdu_fexp_sum"] > 18_000_000
    assert metrics["enemdu_dpa_match_pct"] >= 98.0
    assert metrics["fricciones_rows"] >= 700
