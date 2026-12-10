# SSR-EC: Motor de Simulación de Mercado Sintético para Ecuador

[![CI](https://img.shields.io/badge/CI-ruff%20%7C%20mypy%20%7C%20pytest-brightgreen.svg)]()
[![Python 3.11+](https://img.shields.io/badge/python-3.11+-blue.svg)](https://www.python.org/downloads/)
[![Data Stack](https://img.shields.io/badge/stack-Polars%20%7C%20DuckDB%20%7C%20Parquet-orange.svg)]()
[![Methodology](https://img.shields.io/badge/methodology-SSR%20(Colgate--Palmolive%20%2F%20PyMC)-green.svg)]()

## Visión y Objetivo

**SSR-EC** es un motor de investigación de mercados sintético calibrado con microdatos públicos del **Ecuador**, basado en la metodología **SSR (*Semantic Similarity Rating*)** publicada por Colgate-Palmolive y PyMC Labs (`arXiv:2510.08338`).

En lugar de pedirle a un LLM que *"califique del 1 al 5"* (lo que produce sesgo hacia el punto medio y asume billetera infinita):
1. **Estratifica perfiles reales** de Ecuador (ENEMDU, Censo 2022, Canasta Familiar Básica, SRI Vehículos, BCE Remesas) respetando factores de expansión (`fexp`) y validando representatividad mediante **Total Variation Distance (TVD)**.
2. **Inyecta presupuesto real y fricciones locales (RAG):** Calcula el ingreso disponible per cápita frente a la Canasta Básica del cantón e inyecta quejas reales extraídas de apps en Ecuador.
3. **Recoge reacciones en texto libre** mediante cliente compatible con **Groq / Gemini / OpenAI**, con reintentos `429`, estimación de tokens (`--dry-run`) y caché en Parquet.
4. **Convierte texto a distribución Likert (1–5)** midiendo la similitud del coseno reescalada ($\gamma = (1+\cos)/2$) contra múltiples sets de frases ancla con offset $\epsilon$ y temperatura por potencia $p^{1/T}$.
5. **Valida contra *Ground Truth* real** usando correlación de Pearson ($r$) y Distancia de Wasserstein-1.

---

## Resultados de Validación — MVP v1.0 (*Ground Truth* en 3 Encuestas Reales de Ecuador)

Validado contra **12 segmentos reales** de **3 fuentes independientes** (**Banco Mundial Global Findex 2024**, **INEC ENEMDU-TIC Julio 2025** y **Superintendencia de Bancos Marzo 2026**) usando `T = 0.50`, `epsilon = 0.01`, `paraphrase-multilingual-MiniLM-L12-v2` en CPU y LLM (`qwen/qwen3.8-27b` / `gemini-3.5-flash-lite`):

- **Cercanía promedio global (12 segmentos):** **`91.0%`** (error medio absoluto: **`±9.0` puntos porcentuales** usando índice `Acepta + 0.5 × Duda`; `90.5%` en escala lineal `(E[X]−1)/4`).
- **Correlación entre los 8 segmentos de Global Findex 2024:** **`r = 0.6450`** (`p = 0.0842`).
- **Cero colapso al punto medio:** PMF agregada `[1: 11.8%, 2: 23.7%, 3: 19.1%, 4: 18.9%, 5: 26.5%]` (`~360` tokens totales por agente).

| Encuesta Real (Ecuador) | Segmento | Dato Real | SSR-EC (%) | Cercanía (%) |
| :--- | :--- | :---: | :---: | :---: |
| **INEC ENEMDU-TIC 2025** *(Internet hogar)* | Zona Rural | 58.7% | 58.7% | **99.9%** |
| **INEC ENEMDU-TIC 2025** *(Internet hogar)* | Zona Urbana | 76.6% | 65.3% | **88.8%** |
| **Superbancos 2026** *(Tarjeta crédito)* | Hombres | 35.8% | 45.5% | **90.2%** |
| **Superbancos 2026** *(Tarjeta crédito)* | Mujeres | 27.9% | 50.4% | **77.5%** |
| **Global Findex 2024** *(Cuenta / Billetera)* | Educ. primaria o menos | 50.1% | 49.0% | **98.9%** |
| **Global Findex 2024** *(Cuenta / Billetera)* | Mujeres | 63.5% | 59.5% | **96.0%** |
| **Global Findex 2024** *(Cuenta / Billetera)* | 40% más pobre | 56.5% | 51.2% | **94.8%** |
| **Global Findex 2024** *(Cuenta / Billetera)* | 60% más rico | 69.9% | 63.9% | **94.0%** |
| **Global Findex 2024** *(Cuenta / Billetera)* | Adultos (25+) | 65.8% | 58.4% | **92.6%** |
| **Global Findex 2024** *(Cuenta / Billetera)* | Jóvenes (18–24) | 60.5% | 52.0% | **91.5%** |
| **Global Findex 2024** *(Cuenta / Billetera)* | Hombres | 65.6% | 50.8% | **85.2%** |
| **Global Findex 2024** *(Cuenta / Billetera)* | Educ. secundaria o más | 72.1% | 54.5% | **82.4%** |

---

## Arquitectura Medallón y Estructura del Repositorio

```text
ssr-ec/
├── pyproject.toml                       # Dependencias y configuración ruff / mypy / pytest
├── Makefile                             # Comandos rápidos (make check, make silver)
├── .env.example                         # Variables de entorno para Groq / Gemini / OpenAI
├── .github/workflows/ci.yml             # CI automático (ruff + mypy + pytest)
├── docs/
│   ├── ARCHITECTURE.md                  # Arquitectura en 4 capas y formulación SSR
│   ├── DATA_CATALOG.md                  # Inventario (~2.4 GB), links oficiales y plan de pivote
│   └── EDA_REPORT.md                    # Auditoría Profile-First de datos crudos y llaves DPA
├── src/ssr_ec/
│   ├── config.py                        # Configuración tipada con pydantic-settings
│   ├── cli.py                           # CLI con Typer (build-warehouse, simulate)
│   ├── etl/
│   │   ├── silver.py                    # Bronze -> Silver Parquet + Data Quality Gates
│   │   └── gold.py                      # Silver -> Gold Parquet + DuckDB (ssr_ec.duckdb)
│   ├── sampling/
│   │   └── stratified.py                # Muestreo fexp + validación TVD de marginales
│   ├── simulation/
│   │   ├── personas.py                  # Constructor de perfiles + RAG de fricciones (846 reseñas)
│   │   ├── llm_client.py                # Cliente HTTP Groq/Gemini/OpenAI, retry 429 y tokens
│   │   └── runner.py                    # Orquestador con caché en Parquet y puntuación SSR
│   └── ssr/
│       ├── anchors.py                   # 3 sets de frases ancla Likert 1-5 (español Ecuador)
│       ├── engine.py                    # Núcleo SSR oficial (PyMC Labs / arXiv:2510.08338)
│       └── validation.py                # Distancia de Wasserstein-1 y correlación de Pearson
├── scripts/
│   ├── validate_ground_truth.py         # Experimento contra Global Findex 2024
│   ├── validate_multi_survey.py         # Validación contra ENEMDU-TIC y Superbancos
│   └── calibrate_ssr.py                 # Barrido offline (temperature, epsilon) sin costo API
└── tests/
    ├── test_ssr_math.py                 # Tests deterministas de PMF, epsilon, T y Wasserstein
    ├── test_sampling.py                 # Tests de reproducibilidad y TVD
    ├── test_simulation.py               # Tests de prompts, --dry-run y caché Parquet
    ├── test_silver_gates.py             # Data Quality Gates de capa Silver
    └── test_gold_gates.py               # Data Quality Gates de capa Gold + muestreo Quito
```

---

## Inicio Rápido

```bash
# 1. Instalar entorno y dependencias
uv sync

# 2. Verificar calidad de código y tests unitarios
.venv/bin/ruff check src tests
.venv/bin/mypy src
.venv/bin/pytest -v -m "not integration"

# 3. Construir capas Silver -> Gold (requiere data/raw/)
.venv/bin/python -m ssr_ec.cli build-warehouse

# 4. Estimar consumo de tokens sin gastar API (--dry-run)
.venv/bin/python -m ssr_ec.cli simulate \
  --concept "Billetera digital sin comisiones con cobro de $2/mes por tarjeta física" \
  --canton 1701 --n 50 --dry-run

# 5. Ejecutar simulación real (requiere GROQ_API_KEY o GEMINI_API_KEY en .env)
.venv/bin/python -m ssr_ec.cli simulate \
  --concept "Billetera digital sin comisiones con cobro de $2/mes por tarjeta física" \
  --canton 1701 --n 50
```

---

## Hoja de Ruta

- **Fase 1 (Completada — MVP v1.0):** ETL Medallón (`ENEMDU + Canasta Básica + SRI Vehículos + BCE Remesas + Play Store`), núcleo SSR oficial, CLI, caché de prompts y validación contra Global Findex 2024 (`r = 0.6315`).
- **Fase 2 (Próxima):** Barrido de calibración `(temperature, epsilon)` sobre caché (0 tokens), integración del Censo 2022 completo (221 cantones y sector censal) y módulo Live de precios/competidores.
- **Fase 3 (B2B):** Integración de REEM 2025 + Catastro RUC/RIMPE + Facturación Electrónica (SRI) para simular decisores comerciales por cantón y código CIIU.
