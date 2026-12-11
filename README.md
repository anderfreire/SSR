<div align="center">
  <img src="docs/assets/logo.svg" alt="SSR-EC Logo" width="96" height="96"/>
  <h1>SSR-EC</h1>
  <p><strong>Synthetic Market Simulation Engine for Ecuador</strong><br/>
  Medallion Data Engineering (Polars + DuckDB) meets Semantic Similarity Rating (<code>arXiv:2510.08338</code>) to simulate Ecuadorian consumer behavior without LLM midpoint bias.</p>

  <p>
    <img src="https://img.shields.io/badge/Python-3.11+-3776AB?style=flat-square&logo=python&logoColor=white" alt="Python 3.11+"/>
    <img src="https://img.shields.io/badge/Data-Polars%20%7C%20DuckDB%20%7C%20Parquet-F97316?style=flat-square" alt="Polars DuckDB Parquet"/>
    <img src="https://img.shields.io/badge/Quality-ruff%20%7C%20mypy%20strict%20%7C%20pytest-10B981?style=flat-square" alt="CI Quality"/>
    <img src="https://img.shields.io/badge/License-Apache%202.0-0284C7?style=flat-square" alt="Apache 2.0"/>
  </p>

  <p>
    <strong>🇺🇸 English</strong> &nbsp;|&nbsp; <a href="README.es.md">🇪🇸 Español</a>
  </p>

  <p>
    <a href="#overview">Overview</a> •
    <a href="#key-results">Key Results</a> •
    <a href="#how-it-works">How It Works</a> •
    <a href="#architecture--data-scale">Architecture & Data Scale</a> •
    <a href="#engineering-invariants">Engineering Invariants</a> •
    <a href="#quickstart">Quickstart</a>
  </p>
</div>

---

## Overview

**SSR-EC** emulates real-world market and consumer surveys by running thousands of synthetic, demographically grounded agents—each built from official Ecuadorian microdata (income, household basket costs, vehicle assets, remittances, and real local app complaints)—instead of relying on generic LLM guesses.

---

## Key Results

Standard LLMs fail at market research because direct 1–5 Likert prompts collapse around `3–4` (courtesy/midpoint bias) and ignore local purchasing power. **SSR-EC** adapts the **Semantic Similarity Rating (SSR)** methodology from Colgate-Palmolive & PyMC Labs (`arXiv:2510.08338`) to Ecuadorian microdata—replacing numeric prompts with free-text reactions projected onto calibrated Spanish anchor embeddings.

- **91.0% average alignment** across **12 real-world demographic segments** from independent Ecuadorian surveys (`±9.0` percentage-point MAE).
- **99.9% match** on rural household internet adoption (`58.7%` real vs. `58.7%` SSR-EC, INEC ENEMDU-TIC 2025) and **94%–96% match** on digital wallet/account ownership across income and gender (World Bank Global Findex 2024).
- **`r = 0.6450` Pearson correlation** across 8 Global Findex 2024 segments (`T = 0.50`, `ε = 0.01`), accurately reproducing income, education, and age adoption gaps.
- **Zero midpoint collapse:** Aggregate Likert PMF spans `[1: 11.8%, 2: 23.7%, 3: 19.1%, 4: 18.9%, 5: 26.5%]` at `~360` total tokens per synthetic agent.

<p align="center">
  <img src="docs/assets/validation_comparison.png" alt="SSR-EC vs Real Ecuadorian Surveys" width="92%"/>
</p>

### Concrete Example: Digital Wallet Adoption in Ecuador

To benchmark **SSR-EC** against real financial behavior, we simulated a digital wallet / mobile financial account concept across **8 demographic segments** (`n = 8` stratified personas per segment, `64` total), injecting each person's real per-capita income margin over the Basic Food Basket and local Play Store complaints (*Deuna*, *Peigo*, *Banco Pichincha*). Without ever seeing survey targets, the simulated adoption curve tracks the **World Bank Global Findex 2024** trend across income, gender, age, and education (`98.9%` match on primary-educated households, `96.0%` on women, `94.7%` on poorest 40%, and `94.0%` on richest 60%):

<p align="center">
  <img src="docs/assets/wallet_adoption_lines.png" alt="Digital Wallet Adoption: Real Global Findex 2024 vs SSR-EC" width="92%"/>
</p>

<p align="center">
  <img src="docs/assets/ssr_pmf_distribution.png" alt="Likert PMF Spread vs Midpoint Collapse" width="88%"/>
</p>

> **Known Limitation (Error Analysis):** In a small-sample (`n=10`) credit-card test against *Superintendencia de Bancos (Mar 2026)*, SSR-EC scored `45.5%` for men (`35.8%` real, `90.2%` match) and `50.4%` for women (`27.9%` real, `77.5%` match). The gap reflects that SSR models **consumer demand intent**, whereas real credit card ownership is gated by bank underwriting and credit-bureau approval.

---

## How It Works

1. **Adapting Official SSR (`arXiv:2510.08338`):** Reimplements PyMC Labs' exact mathematical core—rescaled cosine similarity $\gamma(r, \ell) = (1 + \cos(r, \ell)) / 2$, minimum-subtraction with Kronecker-delta $\epsilon$, and power temperature scaling $p^{1/T}$—paired with 3 paraphrased Ecuadorian Spanish anchor sets.
2. **Stratified Real Personas:** Samples real survey respondents weighted by INEC expansion factors (`fexp`) and verifies marginal fidelity via **Total Variation Distance (TVD < 0.08)** on gender, age, and budget tier before calling any LLM.
3. **Budget & Local Friction Injection:** Computes real discretionary income (`household per-capita income − city Basic Food Basket`) and retrieves relevant local app complaints (`min_score ≥ 0.30`) via CPU embeddings.
4. **LLM Execution & Zero-Token Calibration:** Queries Groq or Gemini with automatic `429/503` backoff, persisting raw responses in Parquet (SHA-256 cache) so `(T, ε)` sweeps run offline in milliseconds.

---

## Architecture & Data Scale

**Data Scale:**
- **Bronze Data Lake (`2.4 GB` curated locally):** `16.9M` Census 2022 records across 221 cantons (staged for Phase 2), `482,754` SRI vehicle valuation rows, `234,453` Central Bank (BCE) remittance rows, `27,369` ENEMDU survey records, and `846` scraped Ecuadorian Play Store reviews (1–3★).
- **Active Gold v1.0 Warehouse (`DuckDB + Parquet`):** Reconciles **`~745k` active rows** (`ENEMDU` representing **`19,091,602`** residents via `fexp`, `SRI` vehicles, `BCE` remittances, and `CFBC` cost-of-living) on CPU in seconds.

```mermaid
flowchart LR
    B["Bronze (data/raw, 2.4 GB)<br/>ENEMDU · Census 2022 · SRI · BCE · Play Store"] --> S["Silver Parquet<br/>UTF-8 · no sentinels · 4-digit DPA"]
    S --> QG["Data Quality Gates<br/>∑fexp = 19.09M · 99.4%+ DPA match"]
    QG --> G["Gold + DuckDB (ssr_ec.duckdb)<br/>Discretionary income · canton metrics"]
    G --> SM["Stratified Sampler (fexp)<br/>TVD < 0.08 marginal check"]
    S --> RAG["Conditional Friction RAG<br/>846 reviews · cosine ≥ 0.30"]
    SM --> LLM["LLM Client (Groq / Gemini)<br/>429/503 retry · SHA-256 Parquet cache"]
    RAG --> LLM
    LLM --> SSR["Official SSR Engine<br/>γ=(1+cos)/2 · ε · p^(1/T)"]
    SSR --> VAL["Ground Truth Validation<br/>Pearson r · Wasserstein-1"]
```

<details>
<summary><strong>Repository Directory Tree</strong></summary>

```text
ssr-ec/
├── pyproject.toml                       # uv dependencies, ruff, mypy strict, pytest markers
├── .github/workflows/ci.yml             # Automated CI: ruff + mypy + pytest
├── docs/
│   ├── assets/                          # Vector logo, banner, and matplotlib validation charts
│   ├── ARCHITECTURE.md                  # 4-layer data design & SSR mathematical specification
│   ├── DATA_CATALOG.md                  # Complete 2.4 GB inventory, URLs & recovery plan
│   └── EDA_REPORT.md                    # Profile-First audit of raw encodings & DPA keys
├── src/ssr_ec/
│   ├── config.py                        # Pydantic v2 settings & Groq/Gemini/OpenAI routing
│   ├── cli.py                           # Typer CLI (build-warehouse, simulate --dry-run)
│   ├── etl/                             # silver.py & gold.py (Polars + DuckDB + Quality Gates)
│   ├── sampling/                        # stratified.py (fexp weighting + TVD verification)
│   ├── simulation/                      # personas.py, llm_client.py, runner.py
│   └── ssr/                             # anchors.py, engine.py (PyMC Labs core), validation.py
├── scripts/                             # validate_ground_truth.py, calibrate_ssr.py, generate_charts.py
└── tests/                               # 12 unit tests + 2 Medallion Data Quality Gate suites
```

</details>

---

## Engineering Invariants

- **Profile-First Data Cleaning:** Raw EDA caught comma-decimal `fexp` (`"102,128..."`), `latin1` encoding in SRI files, 5-digit prefixed SRI canton codes (`21701` -> `1701`), and INEC income sentinels (`-1`, `999999`). All invariants are enforced by automated Data Quality Gates (`∑fexp ∈ [17.5M, 20.5M]`, `≥98%` DPA join coverage, `0` negative/sentinel incomes).
- **Zero-GPU CPU Efficiency:** Polars + DuckDB + `MiniLM` CPU embeddings process the full Medallion pipeline and scoring without GPU infrastructure.
- **Deterministic Reproducibility:** Fixed `seed=42` stratified sampling and SHA-256 Parquet prompt caching decouple expensive LLM generation from offline `(T, ε)` calibration.
- **Domain-Agnostic Simulation:** System prompts avoid hardcoded product categories, and `FrictionRetriever` enforces a `min_score ≥ 0.30` cosine threshold so app-store complaints are never injected into unrelated physical-product simulations.

---

## Security & Data Hygiene

- **No PII:** Only anonymized public microdata is processed; LLM provider credentials are injected at runtime via environment variables.
- **CI/CD Enforced:** GitHub Actions runs `ruff check`, `ruff format --check`, `mypy --strict`, and `pytest` (`0` warnings) on every push.

---

## Tech Stack

| Layer | Technology |
| :--- | :--- |
| **ETL & Warehouse** | `Polars`, `DuckDB`, `Apache Parquet`, `fastexcel` |
| **NLP & Statistics** | `sentence-transformers`, `NumPy`, `SciPy` (`wasserstein_distance`, `pearsonr`) |
| **LLM & Simulation** | `Groq` / `Google Gemini` (OpenAI-compatible stdlib client), `Typer`, `Pydantic v2` |
| **Quality & Viz** | `uv`, `ruff`, `mypy` (strict), `pytest`, `matplotlib`, `GitHub Actions` |

---

## Quickstart

```bash
# 1. Install environment & dependencies
uv sync

# 2. Run linter, strict type-checking, and unit tests
.venv/bin/ruff check src tests
.venv/bin/mypy src
.venv/bin/pytest -v -m "not integration"

# 3. Build Silver & Gold layers + DuckDB (requires data/raw/)
.venv/bin/python -m ssr_ec.cli build-warehouse

# 4. Estimate token usage without spending API quota (--dry-run)
.venv/bin/python -m ssr_ec.cli simulate \
  --concept "Local parcel delivery service at $2.50 flat fee" \
  --canton 1701 --n 50 --dry-run

# 5. Run live SSR simulation (requires GROQ_API_KEY or GEMINI_API_KEY in .env)
.venv/bin/python -m ssr_ec.cli simulate \
  --concept "Local parcel delivery service at $2.50 flat fee" \
  --canton 1701 --n 50
```

<details>
<summary><strong>Technical Documentation & Reports</strong></summary>

- [Architecture & Mathematical Spec](docs/ARCHITECTURE.md)
- [Ecuadorian Data Catalog & Recovery Plan](docs/DATA_CATALOG.md)
- [Profile-First EDA & Join-Key Audit](docs/EDA_REPORT.md)

</details>

---

## License

Code is licensed under the [Apache License 2.0](LICENSE). Public statistical microdata remains the property of its respective Ecuadorian and international institutions (INEC, SRI, BCE, Superintendencia de Bancos, World Bank).
