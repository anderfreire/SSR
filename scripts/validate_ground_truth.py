"""Phase 1 Ground Truth validation: SSR-EC vs. Global Findex 2024 (Ecuador)."""

import hashlib
import json
from pathlib import Path

import numpy as np
import polars as pl

from ssr_ec.config import settings
from ssr_ec.sampling.stratified import sample_personas
from ssr_ec.simulation.llm_client import OpenAICompatibleClient
from ssr_ec.simulation.personas import (
    SYSTEM_PROMPT_EC,
    FrictionRetriever,
    format_persona_prompt,
)
from ssr_ec.ssr.anchors import PURCHASE_INTENT_ANCHORS
from ssr_ec.ssr.engine import SSREngine
from ssr_ec.ssr.validation import validate_across_segments, validate_distribution

CONCEPT = (
    "Abrir y usar una cuenta bancaria básica o billetera digital móvil "
    "(como Deuna, peiGo o cuenta de ahorros) para recibir ingresos y hacer pagos diarios"
)


def _load_findex_2024(path: Path) -> dict[str, float]:
    rows = json.loads(path.read_text(encoding="utf-8"))
    return {r["name"]: float(r["value"]) for r in rows if r["year"] == "2024"}


def _load_cache(path: Path) -> dict[str, str]:
    if not path.exists():
        return {}
    df = pl.read_parquet(path)
    return dict(zip(df["prompt_hash"].to_list(), df["response_text"].to_list(), strict=True))


def _save_cache(path: Path, cache: dict[str, str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    pl.DataFrame({"prompt_hash": list(cache.keys()), "response_text": list(cache.values())}).write_parquet(path)


def main(n_per_segment: int = 8) -> None:
    gold = pl.read_parquet(settings.data_gold_dir / "gold_personas.parquet")
    fricciones = pl.read_parquet(settings.data_silver_dir / "fricciones_ec.parquet")
    findex = _load_findex_2024(settings.data_raw_dir / "worldbank" / "global_findex_ecuador.json")

    engine = SSREngine(model_name=settings.embedding_model, anchor_sets=PURCHASE_INTENT_ANCHORS)
    retriever = FrictionRetriever(fricciones, engine.model)
    fr_list = retriever.retrieve(CONCEPT, top_k=2)

    endpoint, api_key = settings.resolve_llm_endpoint()
    client = OpenAICompatibleClient(
        endpoint_url=endpoint,
        api_key=api_key,
        model=settings.llm_model,
        min_delay_seconds=0.3,
    )

    cache_path = settings.data_gold_dir / "validation_cache.parquet"
    cache = _load_cache(cache_path)

    # Income quantile threshold for poorest 40% vs richest 60%
    valid_ing = gold.filter(pl.col("ingpc").is_not_null())
    q40 = float(valid_ing["ingpc"].quantile(0.40) or 150.0)

    segments: list[tuple[str, pl.DataFrame, float]] = [
        ("Mujeres", gold.filter(pl.col("sexo") == 2), findex["account_ownership_female_pct"]),
        ("Hombres", gold.filter(pl.col("sexo") == 1), findex["account_ownership_male_pct"]),
        ("Jovenes_18_24", gold.filter(pl.col("edad").is_between(18, 24)), findex["account_ownership_young_pct"]),
        ("Adultos_25_mas", gold.filter(pl.col("edad") >= 25), findex["account_ownership_older_pct"]),
        ("40pct_mas_pobre", valid_ing.filter(pl.col("ingpc") <= q40), findex["account_ownership_poorest40_pct"]),
        ("60pct_mas_rico", valid_ing.filter(pl.col("ingpc") > q40), findex["account_ownership_richest60_pct"]),
        ("Educ_primaria_o_menos", gold.filter(pl.col("nivel_educativo") <= 4), findex["account_ownership_primary_edu_pct"]),
        ("Educ_secundaria_o_mas", gold.filter(pl.col("nivel_educativo") >= 6), findex["account_ownership_secondary_edu_pct"]),
    ]

    sim_means: list[float] = []
    real_pcts: list[float] = []
    all_pmfs: list[np.ndarray] = []
    segment_results: list[dict[str, object]] = []
    api_calls = 0

    for seg_name, seg_df, real_pct in segments:
        sampled, _ = sample_personas(seg_df, n=n_per_segment, seed=settings.ssr_seed)
        responses: list[str] = []
        for row in sampled.iter_rows(named=True):
            prompt = format_persona_prompt(row, concept=CONCEPT, frictions=fr_list)
            h = hashlib.sha256(f"{settings.llm_model}::{prompt}".encode()).hexdigest()[:24]
            if h in cache:
                responses.append(cache[h])
            else:
                res = client.complete(SYSTEM_PROMPT_EC, prompt)
                cache[h] = res.text
                responses.append(res.text)
                api_calls += 1

        probs = engine.score_responses(responses)
        seg_pmf = np.mean(probs, axis=0)
        seg_mean = float(np.dot(seg_pmf, np.array([1.0, 2.0, 3.0, 4.0, 5.0])))
        # P(adopt) = P(Likert >= 4) + 0.5 * P(Likert == 3) as directional adoption index
        adopt_idx = float(seg_pmf[3] + seg_pmf[4] + 0.5 * seg_pmf[2]) * 100.0

        all_pmfs.append(probs)
        sim_means.append(seg_mean)
        real_pcts.append(real_pct)
        segment_results.append(
            {
                "segment": seg_name,
                "n": len(responses),
                "real_findex_2024_pct": round(real_pct, 2),
                "ssr_mean_1_to_5": round(seg_mean, 3),
                "ssr_adoption_idx_pct": round(adopt_idx, 1),
                "pmf": [round(float(x), 3) for x in seg_pmf],
            }
        )
        print(f"{seg_name:24s} | Real={real_pct:5.2f}% | SSR E[X]={seg_mean:.3f} | PMF={[round(float(x),2) for x in seg_pmf]}")
        if api_calls > 0:
            _save_cache(cache_path, cache)

    if api_calls > 0:
        _save_cache(cache_path, cache)

    r, p_val = validate_across_segments(sim_means, real_pcts)
    agg_ssr_pmf = np.mean(np.vstack(all_pmfs), axis=0)

    # Compare against uncalibrated LLM baseline (typical midpoint/optimistic collapse: mostly 4s)
    baseline_pmf = np.array([0.0, 0.0, 0.25, 0.55, 0.20], dtype=np.float64)
    w_vs_baseline = validate_distribution(agg_ssr_pmf, baseline_pmf)

    report = {
        "ground_truth": "World Bank Global Findex 2024 (Ecuador)",
        "model": settings.llm_model,
        "n_per_segment": n_per_segment,
        "api_calls": api_calls,
        "pearson_r": round(r, 4),
        "p_value": round(p_val, 5),
        "ssr_aggregate_pmf": [round(float(x), 4) for x in agg_ssr_pmf],
        "wasserstein_ssr_vs_uncalibrated_baseline": round(w_vs_baseline.wasserstein_dist, 4),
        "segments": segment_results,
    }

    out_path = settings.data_gold_dir / "validation_report_findex2024.json"
    out_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n=== VALIDATION SUMMARY ===")
    print(f"Pearson r (SSR mean vs Global Findex 2024 across 8 segments): r = {r:.4f} (p = {p_val:.4f})")
    print(f"SSR Aggregate PMF: {[round(float(x), 3) for x in agg_ssr_pmf]}")
    print(f"Report saved to {out_path}")


if __name__ == "__main__":
    main()
