<p align="center">
  <img src="docs/assets/banner.svg" alt="SSR-EC Banner" width="100%"/>
</p>

<p align="center">
  <img src="https://img.shields.io/badge/CI-ruff%20%7C%20mypy%20strict%20%7C%20pytest-brightgreen.svg" alt="CI"/>
  <img src="https://img.shields.io/badge/python-3.11+-blue.svg" alt="Python 3.11+"/>
  <img src="https://img.shields.io/badge/stack-Polars%20%7C%20DuckDB%20%7C%20Parquet-orange.svg" alt="Data Stack"/>
  <img src="https://img.shields.io/badge/SSR-arXiv%3A2510.08338-green.svg" alt="SSR Paper"/>
</p>

## Resumen Técnico

**SSR-EC** es un motor de simulación de mercado sintético para **Ecuador**, basado en la metodología **SSR (*Semantic Similarity Rating*)** publicada por Colgate-Palmolive y PyMC Labs (`arXiv:2510.08338`), acoplado a una arquitectura **Medallón (`Bronze -> Silver -> Gold`)** sobre microdatos socioeconómicos oficiales.

En lugar de pedir calificaciones numéricas directas a un LLM (que sufren de sesgo de cortesía al punto medio y asumen capacidad de gasto ilimitada), el pipeline:
1. **Sanea y unifica microdatos heterogéneos** (`INEC ENEMDU`, `Canasta Básica`, `Censo 2022`, `SRI Vehículos`, `BCE Remesas`, `Google Play EC`) bajo un catálogo maestro DPA (`canton_id` de 4 dígitos).
2. **Muestrea perfiles estratificados** respetando factores de expansión (`fexp`) y verificando representatividad marginal mediante **Total Variation Distance (TVD)**.
3. **Inyecta restricción presupuestaria real y fricciones locales (RAG)** en prompts compactos (`~360` tokens totales/agente) hacia `Groq` o `Gemini`, con *backoff* `429/503` y caché determinista en Parquet.
4. **Proyecta texto libre a distribuciones Likert `[1..5]`** mediante similitud del coseno reescalada ($\gamma = (1+\cos)/2$), delta de Kronecker $\epsilon$ en el mínimo y escalado por potencia $p^{1/T}$.
5. **Valida contra *Ground Truth* oficial** usando correlación de Pearson ($r$) y Distancia de Wasserstein-1.

---

## Arquitectura del Sistema

```mermaid
flowchart LR
    B["Bronze (data/raw, ~2.4 GB)<br/>ENEMDU · Censo · Canasta · SRI · BCE · Play Store"] --> S["Silver Parquet<br/>UTF-8 · sin centinelas · DPA 4 dígitos"]
    S --> QG["Data Quality Gates<br/>∑fexp ≈ 19.09M · 0 ingresos inválidos"]
    QG --> G["Gold + DuckDB (ssr_ec.duckdb)<br/>Ingreso disponible · métricas cantonales"]
    G --> SM["Stratified Sampler (fexp)<br/>Validación TVD en sexo/edad/bolsillo"]
    S --> RAG["Friction RAG (846 reseñas 1-3★)<br/>Umbral coseno ≥ 0.30"]
    SM --> LLM["LLM Client (Groq / Gemini)<br/>Retry 429/503 · Parquet Cache"]
    RAG --> LLM
    LLM --> SSR["SSR Engine (PyMC Labs)<br/>γ=(1+cos)/2 · ε · p^(1/T)"]
    SSR --> VAL["Validación Ground Truth<br/>Pearson r · Wasserstein-1"]
```

---

## Ingeniería de Datos y *Data Quality Gates*

| Capa / Proceso | Hallazgos reales resueltos en EDA | Gate automatizado (`pytest`) |
| :--- | :--- | :--- |
| **INEC ENEMDU (`27,369` filas)** | `fexp` con coma decimal (`102,128...`), BOM UTF-8, centinelas `ingrl` (`-1`, `999999`) | `17.5M ≤ ∑fexp ≤ 20.5M` (**`19,091,602`**), `0` centinelas/negativos |
| **Cruce Geográfico DPA** | `ciudad` sin zero-pad (`10150`), SRI `CANTÓN` 5 dígitos (`21701`), DPA `adm2_srcid` (`EC0101`) | Match DPA: **99.4%** ENEMDU, **99.5%** SRI, **99.1%** BCE |
| **Canasta Básica + Activos** | Parser multi-encabezado CFBC Oct 2026 (`$786–$896` hogar) + SRI `latin1` + BCE `\|` | `0` nulos en `cfbc_hogar_usd`, `∑fexp` invariante tras *join* Gold |
| **Muestreador (`sampling/`)** | Submuestreo proporcional `n=200–300` con semilla fija (`seed=42`) | `TVD < 0.08` en `sexo`, `grupo_edad` y `presupuesto_tier` (Quito `n=300`) |

---

## Validación Empírica (*Ground Truth* Ecuador)

Configuración validada: `anchors_v1` (3 sets), `T = 0.50`, `epsilon = 0.01`, embeddings `paraphrase-multilingual-MiniLM-L12-v2` en CPU.

### 1. Validación Principal (Adopción y Brechas Socioeconómicas)

| Encuesta Real | Segmento | Dato Real | SSR-EC (%) | Cercanía (%) |
| :--- | :--- | :---: | :---: | :---: |
| **INEC ENEMDU-TIC (Jul 2025)** *(Internet hogar)* | Zona Rural | **58.7%** | **58.7%** | **99.9%** |
| **INEC ENEMDU-TIC (Jul 2025)** *(Internet hogar)* | Zona Urbana | **76.6%** | **65.3%** | **88.8%** |
| **Global Findex (2024)** *(Cuenta / Billetera)* | Educ. primaria o menos | **50.1%** | **49.0%** | **98.9%** |
| **Global Findex (2024)** *(Cuenta / Billetera)* | Mujeres | **63.5%** | **59.5%** | **96.0%** |
| **Global Findex (2024)** *(Cuenta / Billetera)* | 40% más pobre | **56.5%** | **51.2%** | **94.8%** |
| **Global Findex (2024)** *(Cuenta / Billetera)* | 60% más rico | **69.9%** | **63.9%** | **94.0%** |
| **Global Findex (2024)** *(Cuenta / Billetera)* | Adultos (25+) | **65.8%** | **58.4%** | **92.6%** |
| **Global Findex (2024)** *(Cuenta / Billetera)* | Jóvenes (18–24) | **60.5%** | **52.0%** | **91.5%** |
| **Global Findex (2024)** *(Cuenta / Billetera)* | Hombres | **65.6%** | **50.8%** | **85.2%** |
| **Global Findex (2024)** *(Cuenta / Billetera)* | Educ. secundaria o más | **72.1%** | **54.5%** | **82.4%** |

- **Correlación entre los 8 segmentos de Global Findex 2024:** **`r = 0.6450`** (`p = 0.0842`).
- **Cero colapso al punto medio:** PMF agregada `[1: 11.8%, 2: 23.7%, 3: 19.1%, 4: 18.9%, 5: 26.5%]`.

### 2. Análisis de Error y Limitaciones Conocidas
- **Superintendencia de Bancos (Marzo 2026 — Tarjeta de Crédito):** En pruebas piloto (`n=10`), SSR-EC obtuvo `45.5%` en hombres (vs. `35.8%` real, cercanía `90.2%`) y `50.4%` en mujeres (vs. `27.9%` real, cercanía `77.5%`).
- **Diagnóstico:** El simulador modela **intención de demanda** del consumidor, no restricciones de oferta ni aprobación crediticia (buró, historial formal), además del ruido muestral esperado con `n=10`. Para productos con filtro de aprobación bancaria, se requiere modelar la elegibilidad como restricción previa en Fase 2.

---

## Decisiones de Arquitectura (*Engineering Trade-offs*)

- **Polars + DuckDB + Parquet en CPU sobre Pandas/Spark:** Procesa archivos censales y del SRI con bajo consumo de RAM, tipado estricto y consultas SQL analíticas sin infraestructura distribuida innecesaria.
- **SSR (`arXiv:2510.08338`) sobre *Direct Likert Prompting*:** Mantiene respuestas abiertas naturales con fricciones reales y desacopla la generación textual de la proyección estadística a escala 1–5.
- **Caché determinista en Parquet:** Cada prompt y respuesta cruda queda persistida con hash SHA-256, permitiendo calibrar `(temperature, epsilon)` y frases ancla con **0 tokens adicionales**.
- **RAG condicional (`min_score ≥ 0.30`):** Evita contaminar simulaciones de productos físicos o presenciales con reseñas de aplicaciones móviles cuando no existe similitud semántica.

---

## Estructura del Repositorio

```text
ssr-ec/
├── pyproject.toml                       # Dependencias y configuración ruff / mypy / pytest
├── Makefile                             # Comandos rápidos (make check, make silver)
├── .env.example                         # Variables de entorno para Groq / Gemini / OpenAI
├── .github/workflows/ci.yml             # CI automático (ruff + mypy + pytest)
├── docs/
│   ├── assets/                          # Isotipo SVG (#12) y banner del repositorio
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
│   │   ├── personas.py                  # Constructor de perfiles + RAG condicional
│   │   ├── llm_client.py                # Cliente Groq/Gemini/OpenAI, retry 429/503 y tokens
│   │   └── runner.py                    # Orquestador con caché Parquet y puntuación SSR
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

# 2. Verificar calidad de código y tests unitarios (0 warnings)
.venv/bin/ruff check src tests
.venv/bin/mypy src
.venv/bin/pytest -v -m "not integration"

# 3. Construir capas Silver -> Gold (requiere data/raw/)
.venv/bin/python -m ssr_ec.cli build-warehouse

# 4. Estimar consumo de tokens sin gastar API (--dry-run)
.venv/bin/python -m ssr_ec.cli simulate \
  --concept "Servicio de entregas locales con tarifa fija de $2.50" \
  --canton 1701 --n 50 --dry-run

# 5. Ejecutar simulación real (requiere GROQ_API_KEY o GEMINI_API_KEY en .env)
.venv/bin/python -m ssr_ec.cli simulate \
  --concept "Servicio de entregas locales con tarifa fija de $2.50" \
  --canton 1701 --n 50
```
