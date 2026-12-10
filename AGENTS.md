# AGENTS.md — Guía de Desarrollo para Agentes y Colaboradores

Este archivo define las reglas operativas, restricciones técnicas y convenciones que cualquier agente de código debe seguir al trabajar en **SSR-EC**.

## 1. Propósito del Proyecto
Construir un motor de simulación de mercado sintético para Ecuador basado en la metodología **SSR (Semantic Similarity Rating)**, calibrado con microdatos públicos ecuatorianos y validado contra encuestas reales (*Ground Truth*) mediante Distancia de Wasserstein.

## 2. Reglas de Alcance (Anti-Overengineering)
- **Prioridad actual: Fase 1 (MVP v1.0).** No implementar conectores B2B (DIEE, SRI, Supercias) ni scraping masivo hasta que el núcleo SSR + validación contra una encuesta pública real de Ecuador esté funcionando y probado.
- **Dominio acotado:** Evaluación de productos digitales, servicios financieros y sensibilidad al precio en Ecuador. Excluir política electoral o proyecciones macroeconómicas especulativas.
- **Sin GPU local requerida:** Todo el ETL y cálculo de embeddings debe correr de forma eficiente en CPU/RAM estándar en Linux.

## 3. Stack Obligatorio y Estándares de Ingeniería
- **Gestor de entorno:** `uv` + `pyproject.toml` (Python 3.11+).
- **ETL y Almacenamiento:** `polars` + `duckdb` + `parquet`. Evitar `pandas` salvo que una librería externa lo exija estrictamente en la frontera de ingestión.
- **Validación y Modelos:** `pydantic>=2.0` para esquemas de configuración y contratos de datos.
- **NLP y Estadística:** `sentence-transformers`, `numpy`, `scipy` (`wasserstein_distance`, `pearsonr`).
- **Calidad de Código:**
  - Tipado estático estricto (`mypy` / `pyright`).
  - Formato y lint con `ruff`.
  - Tests unitarios y de integridad con `pytest`.
  - Nunca hardcodear credenciales o API keys; usar variables de entorno (`.env` / `pydantic-settings`).

## 4. Convenciones de Arquitectura
- Mantener separación estricta de responsabilidades bajo `src/ssr_ec/`:
  - `etl/`: Ingesta y limpieza de fuentes brutas hacia DuckDB/Parquet.
  - `sampling/`: Muestreo estratificado respetando factores de expansión (`fexp`).
  - `simulation/`: Construcción de personas, inyección de presupuesto/fricciones y llamadas al LLM.
  - `ssr/`: Lógica pura de embeddings, frases ancla, conversión a probabilidades y métricas de validación (sin acoplamiento a llamadas LLM).
- Toda métrica o transformación crítica (ej. normalización SSR, cálculo de deciles ponderados, Wasserstein) debe tener pruebas unitarias deterministas en `tests/`.

## 5. Rigor de Datos y Protocolo Profile-First (Obligatorio)
- **Profile-First antes de diseñar o codificar ETL:** Ningún agente puede diseñar esquemas SQL finales ni pipelines de transformación sin haber inspeccionado primero los archivos crudos reales (encoding, delimitadores, decimales, nulos, códigos centinela INEC como `99`/`999999` y llaves geográficas DPA).
- **Arquitectura Medallón (`Bronze -> Silver -> Gold`):**
  - `data/raw/` (*Bronze*): Crudos inmutables tal como se descargaron.
  - `data/silver/` (*Silver*): Parquet limpio, tipado en UTF-8, sin centinelas ni decimales rotos, con `canton_id` (4 dígitos DPA) validado al 100%.
  - `data/gold/` (*Gold* + DuckDB): Tablas analíticas finales listas para muestreo y RAG.
- **Data Quality Gates:** Todo ETL debe validar automáticamente sumas de `fexp`, integridad referencial (`persona -> hogar -> vivienda`), ausencia de centinelas/nulos en variables de bolsillo y consistencia de probabilidades SSR ($\sum p_k = 1.0$).
- **Auditoría de Ground Truth y Muestra:** Verificar antes de simular que las preguntas objetivo tienen escala ordinal válida y que la muestra estratificada reproduce las marginales reales del cantón.
- **Trazabilidad y Caché LLM:** Guardar siempre con `seed` fijo los prompts y respuestas crudas del LLM en Parquet/DuckDB para auditar y recalibrar anclas sin repetir costo de API.

## 6. Estado Actual del Repositorio
- **Etapa:** **MVP v1.0 completado y validado.**
  - Capa `Bronze` (`data/raw/`, ~2.4 GB), Capa `Silver` (`dim_canton`, `enemdu_personas`, `fricciones_ec`), Capa `Gold` (`dim_canton_metrics`, `gold_personas`, `ssr_ec.duckdb`) y *Data Quality Gates* funcionando.
  - Núcleo SSR alineado a `pymc-labs/semantic-similarity-rating`, muestreador `fexp` con TVD, cliente Groq/Gemini con retry `429` y caché Parquet, CLI Typer y `12/12` tests unitarios pasando (`ruff` + `mypy strict` limpios).
  - Validación empírica contra **Global Findex 2024 (Ecuador)**: **`r = 0.6315`** across 8 segmentos (`data/gold/validation_report_findex2024.json`).
- **Próximo hito:** Calibración offline `(temperature, epsilon)` sobre respuestas cacheadas (0 tokens) y expansión gradual a Fase 2 (Censo 2022 completo) y Fase 3 (B2B).
