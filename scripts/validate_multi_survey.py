"""Multi-survey validation: INEC ENEMDU-TIC 2025 + Superintendencia de Bancos 2026."""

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


def _load_cache(path: Path) -> dict[str, str]:
    if not path.exists():
        return {}
    df = pl.read_parquet(path)
    return dict(zip(df["prompt_hash"].to_list(), df["response_text"].to_list(), strict=True))


def _save_cache(path: Path, cache: dict[str, str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    pl.DataFrame(
        {"prompt_hash": list(cache.keys()), "response_text": list(cache.values())}
    ).write_parquet(path)


def run_segment(
    name: str,
    seg_df: pl.DataFrame,
    concept: str,
    real_pct: float,
    engine: SSREngine,
    retriever: FrictionRetriever,
    client: OpenAICompatibleClient,
    cache: dict[str, str],
    n: int = 10,
) -> dict[str, object]:
    sampled, _ = sample_personas(seg_df, n=n, seed=settings.ssr_seed)
    frictions = retriever.retrieve(concept, top_k=2, min_score=0.30)
    responses: list[str] = []
    calls = 0

    for row in sampled.iter_rows(named=True):
        prompt = format_persona_prompt(row, concept=concept, frictions=frictions)
        h = hashlib.sha256(f"{settings.llm_model}::{prompt}".encode()).hexdigest()[:24]
        if h in cache:
            responses.append(cache[h])
        else:
            res = client.complete(SYSTEM_PROMPT_EC, prompt)
            cache[h] = res.text
            responses.append(res.text)
            calls += 1

    embs = engine.encode_responses(responses)
    probs = engine.score_embeddings(embs, temperature=0.50, epsilon=0.01)
    pmf = np.mean(probs, axis=0)
    mean_score = float(np.dot(pmf, np.array([1.0, 2.0, 3.0, 4.0, 5.0])))
    reject_pct = float(pmf[0] + pmf[1]) * 100.0
    doubt_pct = float(pmf[2]) * 100.0
    accept_pct = float(pmf[3] + pmf[4]) * 100.0

    return {
        "segment": name,
        "real_pct": round(real_pct, 2),
        "ssr_mean_5": round(mean_score, 2),
        "reject_pct": round(reject_pct, 1),
        "doubt_pct": round(doubt_pct, 1),
        "accept_pct": round(accept_pct, 1),
        "api_calls": calls,
    }


def main() -> None:
    gold = pl.read_parquet(settings.data_gold_dir / "gold_personas.parquet")
    fricciones = pl.read_parquet(settings.data_silver_dir / "fricciones_ec.parquet")
    sb_data = json.loads(
        (settings.data_raw_dir / "superbancos" / "boletin_inclusion_marzo_2026.json").read_text()
    )

    engine = SSREngine(
        model_name=settings.embedding_model,
        anchor_sets=PURCHASE_INTENT_ANCHORS,
        temperature=0.50,
        epsilon=0.01,
    )
    retriever = FrictionRetriever(fricciones, engine.model)
    endpoint, api_key = settings.resolve_llm_endpoint()
    client = OpenAICompatibleClient(
        endpoint_url=endpoint,
        api_key=api_key,
        model=settings.llm_model,
        min_delay_seconds=0.2,
    )

    cache_path = settings.data_gold_dir / "multi_survey_cache.parquet"
    cache = _load_cache(cache_path)

    # Survey 1: INEC ENEMDU-TIC Jul 2025 (Internet en el hogar: Urbano 76.59% vs Rural 58.72%)
    concept_tic = "Contratar un servicio de internet fijo o plan de datos mensual para el hogar"
    # Survey 2: Superintendencia de Bancos Mar 2026 (Tarjeta de credito: Hombres 35.76% vs Mujeres 27.90%)
    concept_tc = "Solicitar y usar una tarjeta de crédito bancaria en Ecuador para compras y diferidos"

    tasks = [
        ("ENEMDU-TIC 2025 (Internet Hogar)", "Zona Urbana", gold.filter(pl.col("area") == 1), concept_tic, 76.59),
        ("ENEMDU-TIC 2025 (Internet Hogar)", "Zona Rural", gold.filter(pl.col("area") == 2), concept_tic, 58.72),
        (
            "Superbancos 2026 (Tarjeta Crédito)",
            "Hombres",
            gold.filter(pl.col("sexo") == 1),
            concept_tc,
            sb_data["financial_product_penetration_pct_mar_2026"]["tarjeta_credito"]["men"],
        ),
        (
            "Superbancos 2026 (Tarjeta Crédito)",
            "Mujeres",
            gold.filter(pl.col("sexo") == 2),
            concept_tc,
            sb_data["financial_product_penetration_pct_mar_2026"]["tarjeta_credito"]["women"],
        ),
    ]

    results = []
    for survey_name, seg_name, df_seg, concept, real_pct in tasks:
        res = run_segment(seg_name, df_seg, concept, real_pct, engine, retriever, client, cache, n=10)
        res["survey"] = survey_name
        results.append(res)
        _save_cache(cache_path, cache)
        print(
            f"[{survey_name}] {seg_name:12s} | Real={res['real_pct']:5.1f}% | "
            f"SSR={res['ssr_mean_5']}/5 | Rechaza={res['reject_pct']}% Duda={res['doubt_pct']}% Acepta={res['accept_pct']}%"
        )

    out_path = settings.data_gold_dir / "multi_survey_report.json"
    out_path.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\nSaved multi-survey report to {out_path}")


if __name__ == "__main__":
    main()
