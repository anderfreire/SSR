"""End-to-end simulation runner with Parquet prompt caching and SSR scoring."""

import hashlib
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import polars as pl
from numpy.typing import NDArray

from ssr_ec.config import settings
from ssr_ec.sampling.stratified import SampleReport, sample_personas
from ssr_ec.simulation.llm_client import (
    ChatBackend,
    OpenAICompatibleClient,
    estimate_prompt_tokens,
)
from ssr_ec.simulation.personas import (
    SYSTEM_PROMPT_EC,
    FrictionRetriever,
    format_persona_prompt,
)
from ssr_ec.ssr.anchors import PURCHASE_INTENT_ANCHORS
from ssr_ec.ssr.engine import SSREngine


@dataclass(frozen=True)
class SimulationSummary:
    """Aggregated SSR simulation output and token telemetry."""

    concept: str
    sample_report: SampleReport
    likert_pmf: NDArray[np.float64]
    expected_mean: float
    estimated_prompt_tokens: int
    actual_total_tokens: int
    api_calls: int
    cache_hits: int
    dry_run: bool


def _prompt_hash(model: str, prompt: str) -> str:
    return hashlib.sha256(f"{model}::{prompt}".encode()).hexdigest()[:24]


def _load_cache(cache_path: Path) -> dict[str, str]:
    if not cache_path.exists():
        return {}
    df = pl.read_parquet(cache_path)
    return dict(zip(df["prompt_hash"].to_list(), df["response_text"].to_list(), strict=True))


def _save_cache(cache_path: Path, cache: dict[str, str]) -> None:
    cache_path.parent.mkdir(parents=True, exist_ok=True)
    df = pl.DataFrame(
        {
            "prompt_hash": list(cache.keys()),
            "response_text": list(cache.values()),
        }
    )
    df.write_parquet(cache_path)


def run_simulation(
    concept: str,
    n: int = 100,
    canton_id: str | None = None,
    seed: int | None = None,
    dry_run: bool = False,
    top_k_frictions: int = 2,
    backend: ChatBackend | None = None,
    ssr_engine: SSREngine | None = None,
    gold_personas_df: pl.DataFrame | None = None,
    fricciones_df: pl.DataFrame | None = None,
    cache_path: Path | None = None,
) -> SimulationSummary:
    """Sample Ecuadorian personas, query LLM (with cache), and score via SSR."""
    use_seed = settings.ssr_seed if seed is None else seed
    gold_df = (
        gold_personas_df
        if gold_personas_df is not None
        else pl.read_parquet(settings.data_gold_dir / "gold_personas.parquet")
    )
    sampled, sample_report = sample_personas(gold_df, n=n, canton_id=canton_id, seed=use_seed)

    engine = ssr_engine or SSREngine(
        model_name=settings.embedding_model,
        anchor_sets=PURCHASE_INTENT_ANCHORS,
    )

    fr_df = (
        fricciones_df
        if fricciones_df is not None
        else pl.read_parquet(settings.data_silver_dir / "fricciones_ec.parquet")
    )
    retriever = FrictionRetriever(fr_df, engine.model)
    frictions = retriever.retrieve(concept, top_k=top_k_frictions)

    prompts = [
        format_persona_prompt(row, concept=concept, frictions=frictions)
        for row in sampled.iter_rows(named=True)
    ]
    est_tokens = sum(estimate_prompt_tokens(SYSTEM_PROMPT_EC, p) for p in prompts)

    if dry_run:
        return SimulationSummary(
            concept=concept,
            sample_report=sample_report,
            likert_pmf=np.full(5, 0.2, dtype=np.float64),
            expected_mean=3.0,
            estimated_prompt_tokens=est_tokens,
            actual_total_tokens=0,
            api_calls=0,
            cache_hits=0,
            dry_run=True,
        )

    if backend is None:
        endpoint, api_key = settings.resolve_llm_endpoint()
        backend = OpenAICompatibleClient(
            endpoint_url=endpoint,
            api_key=api_key,
            model=settings.llm_model,
        )

    c_path = cache_path or (settings.data_gold_dir / "llm_cache.parquet")
    cache = _load_cache(c_path)

    responses: list[str] = []
    api_calls = 0
    cache_hits = 0
    actual_tokens = 0

    for prompt in prompts:
        h = _prompt_hash(settings.llm_model, prompt)
        if h in cache:
            responses.append(cache[h])
            cache_hits += 1
        else:
            res = backend.complete(SYSTEM_PROMPT_EC, prompt)
            cache[h] = res.text
            responses.append(res.text)
            api_calls += 1
            actual_tokens += res.total_tokens

    if api_calls > 0:
        _save_cache(c_path, cache)

    probs_matrix = engine.score_responses(responses)
    agg_pmf = np.asarray(np.mean(probs_matrix, axis=0), dtype=np.float64)
    mean_rating = float(np.dot(agg_pmf, np.array([1.0, 2.0, 3.0, 4.0, 5.0])))

    return SimulationSummary(
        concept=concept,
        sample_report=sample_report,
        likert_pmf=agg_pmf,
        expected_mean=round(mean_rating, 3),
        estimated_prompt_tokens=est_tokens,
        actual_total_tokens=actual_tokens,
        api_calls=api_calls,
        cache_hits=cache_hits,
        dry_run=False,
    )
