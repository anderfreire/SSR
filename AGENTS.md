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
  - Núcleo SSR alineado a `pymc-labs/semantic-similarity-rating`, muestreador `fexp` con TVD, cliente Groq/Gemini con retry `429/503` y caché Parquet, CLI Typer y `12/12` tests unitarios pasando (`ruff` + `mypy strict` limpios, `0` warnings).
  - Validación empírica (`T=0.50, epsilon=0.01`): **`91.0%` de cercanía promedio** en 12 segmentos de 3 encuestas reales (`r = 0.6450` en Global Findex 2024; `99.9%` en internet rural ENEMDU-TIC 2025).
- **Próximo hito:** Expansión gradual a Fase 2 (Censo 2022 completo, Score NSE, capa Live de precios) y Fase 3 (B2B).

## 7. Protocolo de Ingreso de Nuevas Fuentes, Ideas o Cambios (Nuevo Chat)
Cuando el usuario abra un chat nuevo e introduzca **una fuente de datos nueva**, **información de negocio** o **una idea/feature**, el agente tiene **PROHIBIDO** codificar o modificar el pipeline de inmediato. Debe ejecutar primero este protocolo de 5 pasos:

1. **Filtro de Alcance y Redundancia (Anti-Overengineering):**
   - Evaluar si aporta señal nueva real o si duplica fuentes ya existentes en `docs/DATA_CATALOG.md` (ej. `ENEMDU`, `Censo 2022`, `SRI`, `BCE`).
   - Clasificar si pertenece a **Fase 1 (core)**, **Fase 2 (granularidad/B2C)** o **Fase 3 (B2B)**. Si está fuera de dominio o rompe el enfoque, proponer **diferirlo o descartarlo** sin rodeos.
2. **Auditoría *Profile-First* (si es fuente de datos):**
   - Inspeccionar primero formato, encoding, delimitadores, decimales, centinelas, llaves DPA (`canton_id`) y cobertura real.
   - Definir si entra como **Batch (`Bronze -> Silver -> Gold`)** o **Live (consulta bajo demanda)**.
3. **Análisis de Impacto (¿Qué puede romper?):**
   - Identificar qué módulos (`etl/`, `sampling/`, `simulation/`, `ssr/`) y contratos de datos se tocan.
   - Regla de aislamiento: **nunca acoplar llamadas LLM al núcleo `ssr/`** ni relajar los *Data Quality Gates* existentes (`∑fexp`, match DPA `≥98%`, `TVD < 0.08`).
   - **Invariantes matemáticos y estadísticos:** Si el cambio introduce métricas, ponderaciones o transformaciones (ej. Score NSE, nuevos pesos muestrales, normalización o distancia), verificar explícitamente propiedades matemáticas: conservación de masa ($\sum p_k = 1.0$, $0 \le p_k \le 1$), monotonicidad esperada, ausencia de `NaN`/`inf` ante divisiones por cero o muestras vacías, y estabilidad de cuantiles ponderados.
4. **Dictamen Técnico Previo (Antes de tocar código):**
   - Entregar al usuario un resumen breve con: **(a) Veredicto** (*Integrar / Diferir / Descartar*), **(b) Cómo entra sin romper nada** (esquema o módulo exacto) y **(c) Qué tests/gates nuevos se requieren**. Esperar confirmación antes de implementar.
5. **Integración Segura y Compuerta de Regresión:**
   - Implementar con pruebas deterministas en `tests/` (incluyendo tests de propiedades matemáticas y casos borde para cualquier fórmula nueva), validar `ruff`, `mypy --strict` y `pytest`.
   - Si el cambio toca prompts, RAG, anclas o ponderaciones, **re-evaluar offline sobre caché** (`scripts/calibrate_ssr.py`) verificando que la **correlación de Pearson ($r$)**, la **Distancia de Wasserstein-1** y la **entropía/dispersión Likert** contra *Ground Truth* no se degradan.
