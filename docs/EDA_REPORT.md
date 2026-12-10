# Reporte de EDA y Auditoría de Datos Crudos (`Paso 0`) — SSR-EC

Este documento resume los hallazgos reales obtenidos al perfilar los archivos crudos en `data/raw/` antes de diseñar esquemas SQL finales o pipelines ETL (`Silver -> Gold`).

---

## 1. Hallazgos Críticos de Saneamiento (Suciedad Real Detectada)

| Archivo | Delimitador / Formato | Problemas Detectados (Saneamiento Obligatorio en Silver) |
| :--- | :--- | :--- |
| **`ENEMDU Persona (2026-05)`**<br>(`27,369` filas, `142` cols) | `;` + BOM UTF-8 (`\ufeffarea`) | 1. **`fexp` usa coma decimal** (ej. `'102,128776766915'`). Al castear directo a float daba `0.0`; requiere `.str.replace(",", ".").cast(Float64)` -> suma real = **`19,091,602.0`**.<br>2. **Centinelas INEC en `ingrl`:** `min = -1.0`, `max = 999999.0` (48 filas con `999999`), mediana `480.0`. Todo `-1` y `>= 999999` debe convertirse a `null`.<br>3. **`ciudad`** viene como entero sin ceros a la izquierda (`10150`). Requiere `zfill(6)` + `slice(0, 4)` para extraer `canton_id` (`0101`). |
| **`ENEMDU TIC (2025-07)`**<br>(`27,509` filas, `171` cols) | `;` + BOM UTF-8 | Misma estructura de `fexp` con coma decimal y espacios vacíos (`""`) en preguntas condicionales (`sd01`, `sd03`) en lugar de `null`. |
| **`Canasta Básica (2026-10)`**<br>(`1.Costo_serie`, `2.Costo_dominios`) | Excel multi-encabezado | Hojas con títulos y filas combinadas arriba; requiere parser dedicado saltando filas de cabecera y normalizando nombres de dominio/ciudad. |
| **`Censo 2022 Cantón`**<br>(`Población` 100 cols, `Hogar` 47 cols) | `;` | Llaves jerárquicas limpias en string: `CANTON` (4 dígitos `'0101'`), `ID_VIV` (11), `ID_HOG` (13), `ID_PER` (17). |
| **`SRI Vehículos Nuevos 2025`**<br>(`482,754` filas) | `;` + encoding **`latin1`** | 1. No es UTF-8 (`CATEGORÍA`, `CANTÓN` fallan sin `encoding="latin1"`).<br>2. **`CANTÓN`** viene con 5 dígitos (`'21701'`, `'10710'`, `'31405'`), donde el primer dígito es prefijo zonal/tipo y `slice(1, 4)` es el código cantonal INEC (`1701`, `0710`, `1405`). |
| **`BCE Remesas`**<br>(`234,453` filas) | `\|` (pipe) + UTF-8 BOM | `cod_canton` de 4 dígitos (`'0901'`). Contiene códigos especiales de no asignado/exterior (`222` códigos únicos). |
| **`DPA Maestro`**<br>(`ecu_admin_boundaries.xlsx`, hoja `ecu_admin2`) | Excel (`224` filas) | **`adm2_pcode`** usa formato `ECU.001.001` (no sirve para cruzar directo). El código INEC real está en **`adm2_srcid`** con prefijo `EC` (`'EC0101'`) -> `.str.replace("EC", "").str.zfill(4)` da el `canton_id` estándar. |

---

## 2. Auditoría de Cruce Geográfico (`canton_id` -> DPA Maestro)

Usando `adm2_srcid` limpio (`0101`..`2403`) como llave primaria de `dim_canton`:

| Fuente | Llave transformada | Cobertura contra DPA (`224` códigos) |
| :--- | :--- | :--- |
| **ENEMDU 2026-05** | `ciudad.zfill(6).slice(0, 4)` | **155 / 156** (99.4%) |
| **SRI Vehículos 2025** | `CANTÓN.zfill(5).slice(1, 4)` | **209 / 210** (99.5%) |
| **BCE Remesas 2025** | `cod_canton.zfill(4)` | **220 / 222** (99.1%) |
| **Censo 2022 Cantón** | `CANTON.zfill(4)` | Nativo 4 dígitos (`0101`, etc.) |

*(Los 1–2 códigos sin cruce corresponden a zonas no delimitadas o registros sin cantón asignado; en Silver se etiquetan explícitamente como `'9999' / 'NO_ASIGNADO'` para no romper integridad referencial).*

---

## 3. Auditoría de *Ground Truth* (Estrategia de Validación Fase 1)

Se verificó la naturaleza real de las encuestas descargadas para evitar métricas inválidas:
1. **Validación por Segmentos (Tasas reales + Correlación de Pearson $r$ + MAE):**
   - **Global Findex 2024 (Ecuador):** Tenencia de cuenta/billetera digital (`64.51%` total) desagregada por sexo, edad (15–24 vs. 25+) e ingreso (40% más pobre vs. 60% más rico).
   - **Superintendencia de Bancos (Marzo 2026):** Penetración de cuentas de ahorro (`91.1%`), tarjetas de crédito (`31.7%`), crédito de consumo (`3.1%`) y canales digitales (`banca celular 58.84%`) por sexo y edad.
   - **ENEMDU-TIC (Julio 2025):** Uso de internet, tenencia de smartphone y analfabetismo digital por área (urbana/rural), etnia y sexo.
2. **Validación Distribucional (Distancia de Wasserstein-1 sobre escala 1–5):**
   - Para evaluar la distribución completa Likert $[1..5]$ con `wasserstein_distance`, en Fase 1 se requiere usar preguntas nativas de escala ordinal (ej. **Quito Cómo Vamos 2026** sobre satisfacción urbana/transporte, o incorporar 1 módulo abierto de **LAPOP / Latinobarómetro Ecuador**), evitando convertir artificialmente preguntas binarias `Sí/No` en escalas 1–5.

---

## 4. Decisión de Diseño para `Paso 1` y `Paso 2`
- **No** cargar el Censo 2022 completo (4.3 GB CSV) en el MVP v1.0 hasta que `ENEMDU + Canasta Básica + TIC + Global Findex + Play Store` pasen todos los *Data Quality Gates* en `Silver` (`data/silver/*.parquet`).
- Implementar el limpiador de `fexp`, centinelas `ingrl` (`-1`, `>=999999`) y normalizador DPA `canton_id` como funciones puras testeadas con `pytest`.
