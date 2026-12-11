<div align="center">
  <img src="docs/assets/logo.svg" alt="SSR-EC Logo" width="96" height="96"/>
  <h1>SSR-EC</h1>
  <p><strong>Motor de Simulación de Mercado Sintético para Ecuador</strong><br/>
  Ingeniería de Datos Medallón (Polars + DuckDB) + <em>Semantic Similarity Rating</em> (<code>arXiv:2510.08338</code>) para simular comportamiento real sin sesgo al punto medio.</p>

  <p>
    <img src="https://img.shields.io/badge/Python-3.11+-3776AB?style=flat-square&logo=python&logoColor=white" alt="Python 3.11+"/>
    <img src="https://img.shields.io/badge/Data-Polars%20%7C%20DuckDB%20%7C%20Parquet-F97316?style=flat-square" alt="Polars DuckDB Parquet"/>
    <img src="https://img.shields.io/badge/Quality-ruff%20%7C%20mypy%20strict%20%7C%20pytest-10B981?style=flat-square" alt="CI Quality"/>
    <img src="https://img.shields.io/badge/License-Apache%202.0-0284C7?style=flat-square" alt="Apache 2.0"/>
  </p>

  <p>
    <a href="README.md">🇺🇸 English</a> &nbsp;|&nbsp; <strong>🇪🇸 Español</strong>
  </p>
</div>

---

## Qué hace el proyecto

**SSR-EC** emula encuestas reales de mercado ejecutando agentes sintéticos alimentados por microdatos socioeconómicos masivos de Ecuador (ingresos reales, costo de canasta básica, activos vehiculares, remesas y quejas locales), evitando las respuestas genéricas de un LLM estándar.

---

## Resultados Clave

Los LLMs estándar fallan en investigación de mercados porque pedirles puntajes del 1 al 5 genera sesgo de cortesía (`3–4`) e ignora la restricción real de bolsillo. **SSR-EC** adapta la metodología **SSR (*Semantic Similarity Rating*)** de Colgate-Palmolive y PyMC Labs (`arXiv:2510.08338`) a microdatos oficiales de Ecuador:

- **91.0% de cercanía promedio** frente a **12 segmentos reales** de encuestas independientes en Ecuador (error medio absoluto `±9.0` puntos porcentuales).
- **99.9% de coincidencia** en adopción de internet rural (`58.7%` real vs. `58.7%` SSR-EC, INEC ENEMDU-TIC 2025) y **94%–96%** en tenencia de cuentas/billeteras digitales por ingreso y género (Global Findex 2024).
- **Correlación `r = 0.6450`** en los 8 segmentos de Global Findex 2024 (`T = 0.50`, `ε = 0.01`), capturando brechas reales de ingresos, educación y edad.
- **Cero colapso al punto medio:** PMF agregada `[1: 11.8%, 2: 23.7%, 3: 19.1%, 4: 18.9%, 5: 26.5%]` con `~360` tokens totales por agente.

<p align="center">
  <img src="docs/assets/validation_comparison.png" alt="SSR-EC vs Encuestas Reales de Ecuador" width="92%"/>
</p>

### Ejemplo Concreto: Adopción de Billeteras Digitales en Ecuador

Para probar **SSR-EC** frente a datos reales de inclusión financiera, simulamos un concepto de billetera digital / cuenta móvil en **8 segmentos demográficos** (`n = 8` personas estratificadas por segmento, `64` en total), inyectando el margen real de ingreso per cápita sobre la Canasta Básica y quejas reales de Google Play Ecuador (*Deuna*, *Peigo*, *Banco Pichincha*). Sin ver nunca los porcentajes reales, la curva simulada sigue de cerca la tendencia del **Global Findex 2024 del Banco Mundial** por ingreso, género, edad y educación (`98.9%` de cercanía en educación primaria o menos, `96.0%` en mujeres, `94.7%` en el 40% más pobre y `94.0%` en el 60% más rico):

<p align="center">
  <img src="docs/assets/wallet_adoption_lines.png" alt="Adopción de Billeteras Digitales: Global Findex 2024 vs SSR-EC" width="92%"/>
</p>

<p align="center">
  <img src="docs/assets/ssr_pmf_distribution.png" alt="Distribución Likert SSR-EC vs Colapso al Punto Medio" width="88%"/>
</p>

> **Análisis de Error y Limitaciones:** En una prueba piloto (`n=10`) de tarjetas de crédito contra la *Superintendencia de Bancos (Mar 2026)*, SSR-EC obtuvo `45.5%` en hombres (`35.8%` real, `90.2%` cercanía) y `50.4%` en mujeres (`27.9%` real, `77.5%` cercanía). El motor mide **intención de demanda**, no filtros de aprobación crediticia ni buró bancario.

---

## Escala de Datos y Arquitectura Medallón

- **Lago de Datos Bronze (`2.4 GB` curados localmente):** `16.9M` registros del Censo 2022 en 221 cantones (listos para Fase 2), `482,754` transacciones vehiculares del SRI, `234,453` registros de remesas del BCE, `27,369` microdatos ENEMDU y `846` reseñas reales (1–3★) de Google Play Ecuador.
- **Almacén Gold v1.0 activo (`DuckDB + Parquet`):** Reconcilia **`~745k` filas activas** (`ENEMDU` representando `19,091,602` habitantes vía `fexp`, `SRI`, `BCE` y `Canasta Básica`) en CPU en segundos.

```mermaid
flowchart LR
    B["Bronze (data/raw, 2.4 GB)<br/>ENEMDU · Censo 2022 · SRI · BCE · Play Store"] --> S["Silver Parquet<br/>UTF-8 · sin centinelas · DPA 4 dígitos"]
    S --> QG["Data Quality Gates<br/>∑fexp = 19.09M · 99.4%+ match DPA"]
    QG --> G["Gold + DuckDB (ssr_ec.duckdb)<br/>Ingreso disponible · métricas cantonales"]
    G --> SM["Stratified Sampler (fexp)<br/>Validación TVD < 0.08"]
    S --> RAG["RAG de Fricciones Condicional<br/>846 reseñas · coseno ≥ 0.30"]
    SM --> LLM["Cliente LLM (Groq / Gemini)<br/>Retry 429/503 · Caché SHA-256"]
    RAG --> LLM
    LLM --> SSR["Núcleo SSR Oficial<br/>γ=(1+cos)/2 · ε · p^(1/T)"]
    SSR --> VAL["Validación Ground Truth<br/>Pearson r · Wasserstein-1"]
```

---

## Inicio Rápido

```bash
uv sync
.venv/bin/ruff check src tests && .venv/bin/mypy src && .venv/bin/pytest -v -m "not integration"
.venv/bin/python -m ssr_ec.cli build-warehouse
.venv/bin/python -m ssr_ec.cli simulate --concept "Servicio de entregas locales a $2.50" --canton 1701 --n 50 --dry-run
```

## Documentación Técnica y Licencia

- [Arquitectura Técnica](docs/ARCHITECTURE.md) | [Catálogo de Datos](docs/DATA_CATALOG.md) | [Reporte EDA](docs/EDA_REPORT.md)
- Código bajo licencia [Apache License 2.0](LICENSE).
