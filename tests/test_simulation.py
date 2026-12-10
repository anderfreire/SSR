"""Deterministic tests for persona prompts, token estimation, and LLM cache."""

from pathlib import Path

import numpy as np
import polars as pl

from ssr_ec.simulation.llm_client import LLMResponse, estimate_prompt_tokens
from ssr_ec.simulation.personas import SYSTEM_PROMPT_EC, format_persona_prompt
from ssr_ec.simulation.runner import run_simulation
from ssr_ec.ssr.anchors import PURCHASE_INTENT_ANCHORS
from ssr_ec.ssr.engine import SSREngine


class _MockBackend:
    def __init__(self) -> None:
        self.calls = 0

    def complete(self, system_prompt: str, user_prompt: str) -> LLMResponse:
        self.calls += 1
        return LLMResponse(
            text="No pagaría $5 al mes porque el sueldo apenas alcanza y esas apps fallan.",
            prompt_tokens=estimate_prompt_tokens(system_prompt, user_prompt),
            completion_tokens=18,
            total_tokens=90,
            latency_ms=12.0,
        )


def test_format_persona_prompt_compact_and_budget_aware() -> None:
    row = {
        "sexo": 2,
        "edad": 32,
        "area": 1,
        "canton_nombre": "Quito",
        "provincia": "Pichincha",
        "nivel_educativo": 9,
        "sector_empleo": 2,
        "presupuesto_tier": "Ajustado",
        "ingpc": 250.0,
        "ingreso_disponible_pc_usd": 36.0,
    }
    prompt = format_persona_prompt(
        row,
        concept="Billetera digital con $2/mes",
        frictions=["[Deuna] Se cae en quincena"],
    )
    assert "Quito" in prompt
    assert "Ajustado" in prompt
    assert "+$36/mes" in prompt
    assert "Deuna" in prompt
    assert estimate_prompt_tokens(SYSTEM_PROMPT_EC, prompt) < 300


def test_simulation_dry_run_and_cache_hit(tmp_path: Path) -> None:
    gold_df = pl.DataFrame(
        {
            "canton_id": ["1701"] * 10,
            "canton_nombre": ["Quito"] * 10,
            "provincia": ["Pichincha"] * 10,
            "area": [1] * 10,
            "sexo": [1, 2] * 5,
            "edad": [25 + i for i in range(10)],
            "grupo_edad": ["18_29"] * 5 + ["30_44"] * 5,
            "nivel_educativo": [6] * 10,
            "sector_empleo": [1] * 10,
            "presupuesto_tier": ["Ajustado"] * 10,
            "ingpc": [260.0] * 10,
            "ingreso_disponible_pc_usd": [45.0] * 10,
            "fexp": [100.0] * 10,
        }
    )
    fr_df = pl.DataFrame(
        {
            "app": ["Deuna"],
            "app_id": ["com.appdeuna.wallet"],
            "score": [1],
            "fecha": ["2026-10-01"],
            "texto": ["Se cae la app en quincena y no deja transferir."],
            "votos_utiles": [5],
        }
    )

    engine = SSREngine(anchor_sets=PURCHASE_INTENT_ANCHORS)
    cache_file = tmp_path / "llm_cache.parquet"

    # 1. Dry run: 0 API calls, estimates tokens
    dry = run_simulation(
        concept="App de gastos $3/mes",
        n=5,
        dry_run=True,
        ssr_engine=engine,
        gold_personas_df=gold_df,
        fricciones_df=fr_df,
        cache_path=cache_file,
    )
    assert dry.dry_run is True
    assert dry.api_calls == 0
    assert dry.estimated_prompt_tokens > 0

    # 2. First real run with mock backend
    mock = _MockBackend()
    res1 = run_simulation(
        concept="App de gastos $3/mes",
        n=5,
        dry_run=False,
        backend=mock,
        ssr_engine=engine,
        gold_personas_df=gold_df,
        fricciones_df=fr_df,
        cache_path=cache_file,
    )
    assert res1.api_calls == 5
    assert res1.cache_hits == 0
    assert np.isclose(float(np.sum(res1.likert_pmf)), 1.0, atol=1e-6)
    assert 1.0 <= res1.expected_mean <= 5.0

    # 3. Second run hits cache: 0 API calls
    res2 = run_simulation(
        concept="App de gastos $3/mes",
        n=5,
        dry_run=False,
        backend=mock,
        ssr_engine=engine,
        gold_personas_df=gold_df,
        fricciones_df=fr_df,
        cache_path=cache_file,
    )
    assert res2.api_calls == 0
    assert res2.cache_hits == 5
    assert mock.calls == 5
