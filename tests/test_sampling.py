"""Deterministic tests for weighted stratified sampling and TVD checks."""

import polars as pl

from ssr_ec.sampling.stratified import sample_personas, total_variation_distance


def test_total_variation_distance_bounds() -> None:
    p = {"A": 0.6, "B": 0.4}
    q = {"A": 0.6, "B": 0.4}
    assert total_variation_distance(p, q) == 0.0
    assert total_variation_distance({"A": 1.0}, {"B": 1.0}) == 1.0


def test_sample_personas_reproducibility_and_marginals() -> None:
    df = pl.DataFrame(
        {
            "canton_id": ["1701"] * 1000,
            "area": [1] * 1000,
            "edad": [25 if i < 600 else 50 for i in range(1000)],
            "sexo": [1 if i % 2 == 0 else 2 for i in range(1000)],
            "grupo_edad": ["18_29" if i < 600 else "45_64" for i in range(1000)],
            "presupuesto_tier": ["Ajustado" if i < 700 else "Holgado" for i in range(1000)],
            "fexp": [100.0 if i < 600 else 50.0 for i in range(1000)],
        }
    )

    s1, rep1 = sample_personas(df, n=250, canton_id="1701", seed=42)
    s2, _ = sample_personas(df, n=250, canton_id="1701", seed=42)

    assert s1.equals(s2)
    assert rep1.sample_size == 250
    assert rep1.tvd_sexo < 0.08
    assert rep1.tvd_grupo_edad < 0.08
    assert rep1.tvd_presupuesto < 0.08
