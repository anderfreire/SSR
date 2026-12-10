"""Offline SSR calibration sweep over (temperature, epsilon) using cached responses (0 tokens)."""

import hashlib
import json
from pathlib import Path

import numpy as np
import polars as pl

from ssr_ec.config import settings
from ssr_ec.sampling.stratified import sample_personas
from ssr_ec.simulation.personas import FrictionRetriever, format_persona_prompt
from ssr_ec.ssr.anchors import PURCHASE_INTENT_ANCHORS, AnchorSet
from ssr_ec.ssr.engine import SSREngine
from ssr_ec.ssr.validation import validate_across_segments

CONCEPT_FINDEX = (
    "Abrir y usar una cuenta bancaria básica o billetera digital móvil "
    "(como Deuna, peiGo o cuenta de ahorros) para recibir ingresos y hacer pagos diarios"
)

REFINED_ANCHORS: list[AnchorSet] = [
    AnchorSet(
        name="direct_intent_ec_v2",
        phrases=(
            "Para nada, lo rechazo totalmente y no lo usaría ni pagaría por esto.",
            "Suena bien en teoría o si fuera gratis, pero no pagaría por esto ni lo usaría.",
            "Me es indiferente, tal vez lo probaría si no tuviera otra opción.",
            "Me parece bastante útil, es muy probable que sí lo use o lo contrate.",
            "De una, lo necesito y lo usaría o pagaría por esto sin pensarlo.",
        ),
    ),
    AnchorSet(
        name="value_for_money_ec_v2",
        phrases=(
            "Es una pérdida total de plata y tiempo, no aporta ningún valor.",
            "No justifica el gasto ni me alcanza el bolsillo, prefiero seguir con lo que ya uso.",
            "Está aceptable, aunque no veo claro si vale lo que cuesta.",
            "Buena relación costo-beneficio, resuelve un problema real que tengo.",
            "Excelente propuesta, vale cada centavo y supera lo que uso actualmente.",
        ),
    ),
    AnchorSet(
        name="trust_adoption_ec_v2",
        phrases=(
            "Me genera desconfianza total, prefiero quedarme con lo tradicional.",
            "No me convence del todo y tengo demasiadas dudas para pagar o adoptarlo.",
            "Tendría que ver si a otros les funciona antes de animarme.",
            "Se ve confiable y práctico, me animaría a probarlo pronto.",
            "Confío plenamente en la idea, lo adoptaría hoy mismo y lo recomendaría.",
        ),
    ),
]


def _load_findex_segments(
    gold: pl.DataFrame,
    findex_path: Path,
    cache_path: Path,
    fr_list: list[str],
    n_per_seg: int = 8,
) -> tuple[list[tuple[str, list[str], float]], int]:
    rows = json.loads(findex_path.read_text(encoding="utf-8"))
    findex = {r["name"]: float(r["value"]) for r in rows if r["year"] == "2024"}

    cache_df = pl.read_parquet(cache_path)
    cache = dict(zip(cache_df["prompt_hash"].to_list(), cache_df["response_text"].to_list(), strict=True))

    valid_ing = gold.filter(pl.col("ingpc").is_not_null())
    q40 = float(valid_ing["ingpc"].quantile(0.40) or 150.0)

    segments_def = [
        ("Mujeres", gold.filter(pl.col("sexo") == 2), findex["account_ownership_female_pct"]),
        ("Hombres", gold.filter(pl.col("sexo") == 1), findex["account_ownership_male_pct"]),
        ("Jovenes_18_24", gold.filter(pl.col("edad").is_between(18, 24)), findex["account_ownership_young_pct"]),
        ("Adultos_25_mas", gold.filter(pl.col("edad") >= 25), findex["account_ownership_older_pct"]),
        ("40pct_mas_pobre", valid_ing.filter(pl.col("ingpc") <= q40), findex["account_ownership_poorest40_pct"]),
        ("60pct_mas_rico", valid_ing.filter(pl.col("ingpc") > q40), findex["account_ownership_richest60_pct"]),
        ("Educ_primaria_o_menos", gold.filter(pl.col("nivel_educativo") <= 4), findex["account_ownership_primary_edu_pct"]),
        ("Educ_secundaria_o_mas", gold.filter(pl.col("nivel_educativo") >= 6), findex["account_ownership_secondary_edu_pct"]),
    ]

    # Note: validation_cache.parquet was hashed with qwen/qwen3.8-27b and the earlier SYSTEM_PROMPT_EC
    # So let's verify hash lookup or fallback to matching order
    out: list[tuple[str, list[str], float]] = []
    hits = 0
    for name, seg_df, real_pct in segments_def:
        sampled, _ = sample_personas(seg_df, n=n_per_seg, seed=settings.ssr_seed)
        resps: list[str] = []
        for row in sampled.iter_rows(named=True):
            prompt = format_persona_prompt(row, concept=CONCEPT_FINDEX, frictions=fr_list)
            h = hashlib.sha256(f"qwen/qwen3.8-27b::{prompt}".encode()).hexdigest()[:24]
            if h in cache:
                resps.append(cache[h])
                hits += 1
        out.append((name, resps, real_pct))
    return out, hits


def main() -> None:
    gold = pl.read_parquet(settings.data_gold_dir / "gold_personas.parquet")
    fricciones = pl.read_parquet(settings.data_silver_dir / "fricciones_ec.parquet")
    findex_path = settings.data_raw_dir / "worldbank" / "global_findex_ecuador.json"
    val_cache_path = settings.data_gold_dir / "validation_cache.parquet"

    base_engine = SSREngine(model_name=settings.embedding_model, anchor_sets=PURCHASE_INTENT_ANCHORS)
    retriever = FrictionRetriever(fricciones, base_engine.model)
    fr_list = retriever.retrieve(CONCEPT_FINDEX, top_k=2)

    segs, hits = _load_findex_segments(gold, findex_path, val_cache_path, fr_list)
    print(f"Loaded {hits} cached Findex responses across {len(segs)} segments.")

    # Held-out San Miguel de Los Bancos responses (last 10 rows in llm_cache.parquet)
    smb_resps = (
        pl.read_parquet(settings.data_gold_dir / "llm_cache.parquet")
        .tail(10)["response_text"]
        .to_list()
    )

    for label, anchors in [("anchors_v1", PURCHASE_INTENT_ANCHORS), ("anchors_v2_condicional", REFINED_ANCHORS)]:
        engine = SSREngine(model_name=settings.embedding_model, anchor_sets=anchors)
        seg_embs = [(name, engine.encode_responses(resps), real_pct) for name, resps, real_pct in segs]
        smb_emb = engine.encode_responses(smb_resps)

        print(f"\n=== {label} ===")
        for temp in [1.0, 0.5, 0.35, 0.25, 0.15]:
            for eps in [0.0, 0.01]:
                sim_means = []
                real_pcts = []
                for _, emb, real_pct in seg_embs:
                    pmf = np.mean(engine.score_embeddings(emb, temperature=temp, epsilon=eps), axis=0)
                    sim_means.append(float(np.dot(pmf, np.array([1.0, 2.0, 3.0, 4.0, 5.0]))))
                    real_pcts.append(real_pct)
                r, p_val = validate_across_segments(sim_means, real_pcts)

                smb_pmf = np.mean(engine.score_embeddings(smb_emb, temperature=temp, epsilon=eps), axis=0)
                smb_mean = float(np.dot(smb_pmf, np.array([1.0, 2.0, 3.0, 4.0, 5.0])))
                print(
                    f"  T={temp:4.2f} eps={eps:4.2f} -> Findex r={r:6.4f} (p={p_val:.4f}) | "
                    f"SMB_heldout E[X]={smb_mean:.3f} PMF={[round(float(x), 2) for x in smb_pmf]}"
                )


if __name__ == "__main__":
    main()
