"""Weighted stratified sampling with marginal representativeness validation."""

from dataclasses import dataclass

import numpy as np
import polars as pl


@dataclass(frozen=True)
class SampleReport:
    """Representativeness diagnostics comparing sample vs. weighted population."""

    sample_size: int
    population_weight_sum: float
    tvd_sexo: float
    tvd_grupo_edad: float
    tvd_presupuesto: float


def _weighted_distribution(df: pl.DataFrame, col: str, weight_col: str | None) -> dict[str, float]:
    """Compute normalized marginal distribution for a categorical column."""
    if weight_col is None:
        agg = df.group_by(col).agg(pl.len().cast(pl.Float64).alias("w"))
    else:
        agg = df.group_by(col).agg(pl.col(weight_col).sum().alias("w"))

    total = float(agg["w"].sum() or 0.0)
    if total <= 0:
        return {}
    return {str(r[col]): float(r["w"]) / total for r in agg.iter_rows(named=True)}


def total_variation_distance(p: dict[str, float], q: dict[str, float]) -> float:
    """Compute TVD = 0.5 * sum(|p(x) - q(x)|) in [0, 1]."""
    keys = set(p) | set(q)
    return 0.5 * sum(abs(p.get(k, 0.0) - q.get(k, 0.0)) for k in keys)


def sample_personas(
    gold_personas: pl.DataFrame,
    n: int = 200,
    canton_id: str | None = None,
    min_edad: int = 18,
    area: int | None = None,
    seed: int = 42,
) -> tuple[pl.DataFrame, SampleReport]:
    """Draw a reproducible, fexp-weighted sample and verify marginal fidelity."""
    if n <= 0:
        raise ValueError("n must be positive.")

    pool = gold_personas.filter(
        (pl.col("edad") >= min_edad) & pl.col("fexp").is_not_null() & (pl.col("fexp") > 0)
    )
    if canton_id is not None:
        pool = pool.filter(pl.col("canton_id") == canton_id)
    if area is not None:
        pool = pool.filter(pl.col("area") == area)

    if pool.height == 0:
        raise ValueError("No personas match the requested filters.")

    sample_n = min(n, pool.height)
    weights = pool["fexp"].to_numpy()
    probs = weights / np.sum(weights)

    rng = np.random.default_rng(seed)
    chosen_idx = rng.choice(pool.height, size=sample_n, replace=False, p=probs)
    sampled = pool[chosen_idx.tolist()]

    report = SampleReport(
        sample_size=sampled.height,
        population_weight_sum=float(weights.sum()),
        tvd_sexo=total_variation_distance(
            _weighted_distribution(pool, "sexo", "fexp"),
            _weighted_distribution(sampled, "sexo", None),
        ),
        tvd_grupo_edad=total_variation_distance(
            _weighted_distribution(pool, "grupo_edad", "fexp"),
            _weighted_distribution(sampled, "grupo_edad", None),
        ),
        tvd_presupuesto=total_variation_distance(
            _weighted_distribution(pool, "presupuesto_tier", "fexp"),
            _weighted_distribution(sampled, "presupuesto_tier", None),
        ),
    )
    return sampled, report
