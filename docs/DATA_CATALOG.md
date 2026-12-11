# Catálogo de Datos, Fuentes y Plan de Recuperación — SSR-EC

Este documento es el **punto de control (*checkpoint*)** de todas las fuentes de datos reales de Ecuador recolectadas en `data/raw/` (~2.4 GB), sus enlaces oficiales, las fuentes pendientes/bloqueadas y el plan de búsqueda y contingencia en caso de tener que reconstruir o pivotar el proyecto.

> **Nota:** `data/raw/` está excluido del control de versiones en `.gitignore` por tamaño.

---

## 1. Inventario de Fuentes Descargadas (`data/raw/`)

### Capa 1 — Demografía, Presupuesto, Conectividad y Activos (B2C)

| Fuente | Archivo local (`data/raw/...`) | Tamaño / Volumen | URL Oficial de Origen | Qué aporta |
| :--- | :--- | :--- | :--- | :--- |
| **INEC — Censo 2022 (Cantón)** | `inec_censo2022/BDD_CPV2022_CANT_CSV.zip`<br>`inec_censo2022/DICCIONARIO_BDD_CANTON.xlsx`<br>`inec_censo2022/4_DICCIONARIO_DE_VARIABLES_CPV_2022.xlsx` | 661 MB (zip)<br>(~5.5 GB CSV)<br>150 KB + 125 KB | [BDD_CPV2022_CANT_CSV.zip](https://www.ecuadorencifras.gob.ec/documentos/web-inec/bd-censo/cantonal/BDD_CPV2022_CANT_CSV.zip)<br>[DICCIONARIO_BDD_CANTON.xlsx](https://www.ecuadorencifras.gob.ec/documentos/web-inec/dicc-censo/2022/DICCIONARIO_BDD_CANTON.xlsx)<br>[HDX Censo 2022](https://data.humdata.org/en/dataset/censo-ecuador-2022) | **~16.9M registros** en 5 tablas (`Población` 100 cols, `Hogar` 47 cols, `Vivienda`, `Emigración`, `Mortalidad`) por los **221 cantones** y área urbana/rural. Incluye educación (`ESCOLA`, `P17_CINE`), mascotas (`H0801`, `H0802`), bienes (`H1001..H1012`), `NBI`, `ANALF_DIG`, `CONDACT`, `RAMA1`. |
| **INEC — Censo 2022 (Sector)** | `inec_censo2022/BDD_CPV2022_SECT_CSV.zip`<br>`inec_censo2022/DICCIONARIO_BDD_SECTOR.xlsx` | 568 MB (zip)<br>158 KB | [BDD_CPV2022_SECT_CSV.zip](https://www.ecuadorencifras.gob.ec/documentos/web-inec/bd-censo/sector/BDD_CPV2022_SECT_CSV.zip)<br>[DICCIONARIO_BDD_SECTOR.xlsx](https://www.ecuadorencifras.gob.ec/documentos/web-inec/dicc-censo/2022/DICCIONARIO_BDD_SECTOR.xlsx) | Desagregación por **parroquia (`PARROQ` 6 dígitos) y sector censal (`I04`)** (`Población` 92 cols, `Hogar` 51 cols). Usar para segmentación intraurbana (Quito/Guayaquil/Cuenca) y rural fina. |
| **INEC — Censo 2022 (Manzana / Localidad)** | `inec_censo2022/BDD_CPV2022_MANLOC_CSV.zip` | 570 MB (zip)<br>(~6.15 GB CSV) | [BDD_CPV2022_MANLOC_CSV.zip](https://www.ecuadorencifras.gob.ec/documentos/web-inec/bd-censo/manzana/BDD_CPV2022_MANLOC_CSV.zip) | Máxima granularidad (`I01`–`I07`: provincia, cantón, parroquia, zona, sector, **manzana `I06`**, **localidad `I07`**; `Población` 91 cols, `Hogar` 53 cols). Excluye etnia, educación especial y OSIG. **Usar solo en geomarketing físico/hiperlocal** (ej. panadería, farmacia o local en un barrio específico) cruzado con OSM. |
| **INEC — ENEMDU (Mayo 2026)** | `inec/enemdu_2026_05_csv.zip`<br>`inec/enemdu_2026_05_diccionario.zip` | 1.4 MB + 35 KB<br>(142 cols en `persona`) | [Portal ENEMDU INEC](https://www.ecuadorencifras.gob.ec/estadisticas-laborales-enemdu/)<br>[CSV Mayo 2026](https://www.ecuadorencifras.gob.ec/documentos/web-inec/EMPLEO/2026/Mayo_2026/2_BDD_DATOS_ABIERTOS_ENEMDU_2026_05_CSV.zip) | Empleo adecuado/subempleo/informalidad, ingresos laborales reales, afiliación IESS y factor de expansión (`fexp`). |
| **INEC — ENIGHUR (2024–2025)** | `inec_enighur/Tabulados_ENIGHUR_2024_2025.zip`<br>`inec_enighur/diccionario_ENIGHUR_2024_2025.zip`<br>`inec_docs/Presentacion_Enighur_2024_2025.pdf` | 31 MB + 822 KB + 6.0 MB | [Portal ENIGHUR INEC](https://www.ecuadorencifras.gob.ec/encuesta-nacional-de-ingresos-y-gastos-de-los-hogares-urbanos-y-rurales/) | Estructura real de ingresos y gastos de hogares urbanos y rurales (2024–2025). |
| **INEC — Canasta Básica e IPC (Oct 2026)** | `inec/canasta_basica_2026_10.xlsx`<br>`inec/estructura_canasta_ipc_2026.xlsx`<br>`inec/ipc_tabulados_2026_10_csv.zip` | 292 KB + 381 KB + 834 KB | [Portal Canasta Básica INEC](https://www.ecuadorencifras.gob.ec/canasta-familiar-basica-de-consumo-cfbc/)<br>[Portal IPC INEC](https://www.ecuadorencifras.gob.ec/indice-de-precios-al-consumidor/) | Costo mensual de Canasta Básica por ciudad y estructura/series oficiales de precios del **IPC** (Oct 2026) para calcular ingreso disponible y precios relativos. |
| **INEC — NSE 2011, Pobreza y DPA** | `inec_docs/Cuestionario_NSE_2011.pdf`<br>`inec_docs/Metodologia_NSE_2011.pdf`<br>`inec_docs/Pobreza_Desigualdad_2025_12.pdf`<br>`inec_docs/ecu_admin_boundaries.xlsx` | 162 KB + 316 KB + 784 KB + 189 KB | [Estratificación NSE INEC](https://www.ecuadorencifras.gob.ec/encuesta-de-estratificacion-del-nivel-socioeconomico/)<br>[HDX COD-AB Ecuador](https://data.humdata.org/dataset/cod-ab-ecu) | Fórmula oficial de 1,000 puntos (**A, B, C+, C−, D**) y **tabla maestra DPA** (`provincia`, `cantón`, `parroquia` con códigos oficiales para cruzar INEC, SRI y BCE). |
| **SRI — Vehículos Nuevos (2025–2026)** | `sri/SRI_Vehiculos_Nuevos_2025.csv`<br>`sri/SRI_Bundle_Completo.zip` (`SRI_Vehiculos_Nuevos_2026.csv`) | 76 MB (482,755 filas)<br>+ 98.2 MB en bundle | [Datos Abiertos SRI](https://www.sri.gob.ec/datasets) | Transacciones vehiculares por `CANTÓN`, `MARCA`, `MODELO`, `CLASE`, `AVALUO` (USD), `CILINDRAJE` y `PERSONA NATURAL - JURIDICA`. Proxy de poder adquisitivo y movilidad. |
| **BCE — Remesas (2025)** | `bce/BDD_Remesas_de_trabajadores.csv`<br>`bce/eren2025anual.pdf` | 35 MB + 3.0 MB | [BDD Remesas BCE](https://contenido.bce.fin.ec/documentos/Estadisticas/SectorExterno/BalanzaPagos/Remesas/BDD_Remesas_de_trabajadores.csv) | Flujos de remesas por **cantón, parroquia, urbano/rural, tipo de entidad** (bancos/cooperativas/remesadoras), monto USD y número de giros. |
| **ARCOTEL — Telecomunicaciones (Jul 2026)** | `arcotel/arcotel_julio_2026.pdf` | 1.4 MB | [Reportes Mensuales ARCOTEL](https://www.arcotel.gob.ec/reportes-estadisticos-mensuales/)<br>[Reporte Julio 2026](https://www.arcotel.gob.ec/wp-content/uploads/2026/09/7.-Julio-2026.pdf) | Líneas móviles activas **prepago vs. pospago** por operadora (Conecel, Otecel, CNT), 14.76M líneas con internet móvil y densidad provincial. |
| **OpenStreetMap — Ecuador** | `osm/ecuador-latest.osm.pbf` | 121 MB | [Geofabrik Ecuador](https://download.geofabrik.de/south-america/ecuador-latest.osm.pbf) | Mapa geoespacial completo de Ecuador (tiendas, supermercados, bancos, cajeros, farmacias, restaurantes) para densidad comercial. |

---

### Capa 2 — Tejido Empresarial B2B y Sistema Financiero

| Fuente | Archivo local (`data/raw/...`) | Tamaño / Volumen | URL Oficial de Origen | Qué aporta |
| :--- | :--- | :--- | :--- | :--- |
| **INEC — REEM 2025 (Empresas)** | `inec_reem/Tabulados_REEM_2025.xlsx`<br>`inec_reem/diccionario_reem.zip` | 2.8 MB + 1.9 MB | [Directorio de Empresas REEM](https://www.ecuadorencifras.gob.ec/directoriodeempresas/) | Distribución empresarial por sector económico (CIIU), tamaño y territorio. |
| **SRI — Bundle Nacional (RUC, Ventas, Recaudación, Fact. Electrónica)** | `sri/SRI_Bundle_Completo.zip` (42 archivos)<br>`sri/sri_recaudacion_2025.csv`<br>`sri/COMPROBANTES_CEL_2025.zip`<br>`sri/EMISORES_CEL_2025.zip`<br>`sri/SRI_RUC_Azuay.zip`, `SRI_RUC_Galapagos.zip` | 697 MB + 96 MB + 85 MB + 5.4 MB + 31 MB | [Datos Abiertos SRI](https://www.sri.gob.ec/datasets) | Catastros RUC de todas las provincias (cantón, parroquia, **CIIU**, régimen **GEN/RIMPE**, obligado contabilidad), ventas 2026, recaudación mensual 2025 por cantón y comprobantes electrónicos. |
| **Superintendencia de Bancos (2026)** | `superbancos/boletin_inclusion_marzo_2026.json`<br>`superbancos/powerbi_indicadores_oct_2026.json` | Estructurados en JSON | [Power BI SB Indicadores](https://app.powerbi.com/view?r=eyJrIjoiYjJmMjdhMWYtMWRmOC00NDdjLTk0MzgtOTBhOTljYzMwNWExIiwidCI6Ijg2ZjA0NzBmLTI1MjgtNGViYi1iNjdiLTM2NDM2YzNhMzBmOCJ9) | Cobertura financiera por provincia/cantón, tenencia de cuentas/tarjetas/créditos por sexo y edad, canales transaccionales (banca celular 58.84%), y **Liquidez, Morosidad Bruta, ROA, ROE** de 26 bancos (Oct 2026). |
| **BCE — Tasas de Interés (Dic 2026)** | `bce/tasas_interes_dic_2026.pdf` | 326 KB | [Tasas de Interés BCE](https://www.bce.fin.ec/tasas-de-interes/) | Tasas activas efectivas máximas vigentes (Consumo `16.77%`, PYMES `9.23%`, Corporativo `7.57%`, Vivienda `4.99%`). |

---

### Capa 3 — Psicografía, Fricciones Reales y Riesgo Local

| Fuente | Archivo local (`data/raw/...`) | Tamaño / Volumen | URL / Herramienta | Qué aporta |
| :--- | :--- | :--- | :--- | :--- |
| **Google Play Ecuador (Reseñas 1–3★)** | `playstore/fricciones_apps_ec.json`<br>`playstore/fricciones_servicios_ec.json` | 846 reseñas (606 + 240) | `google-play-scraper` (`country="ec"`, `lang="es"`) | Quejas reales y jerga ecuatoriana de banca/delivery (*Deuna*, *Pichincha*, *Guayaquil*, *Peigo*, *Produbanco*, *PedidosYa*) y movilidad/telecom/trámites (*inDrive*, *Uber*, *Mi Claro*, *IESS*, *SRI SIMAR*) para RAG de fricciones. |
| **Consejo de la Judicatura (Sept 2026)** | `judicatura/cj_datoscausas_2026septiembre.ods` | 261,506 filas | `datosabiertos.gob.ec` (subida manual) | Causas judiciales por cantón; filtrable en Fase 2 por estafas informáticas / cobranzas para índice de desconfianza local. |

---

### Capa 4 — *Ground Truth* (Validación Matemática y Encuestas Reales)

| Fuente | Archivo local (`data/raw/...`) | Tamaño / Volumen | URL Oficial de Origen | Qué aporta |
| :--- | :--- | :--- | :--- | :--- |
| **INEC — ENEMDU TIC (Jul 2025)** | `inec/enemdu_tics_2025_07_csv.zip`<br>`inec/tics_2025_07_tabulados.xlsx` | 1.4 MB + 617 KB<br>(171 cols) | [Portal TIC INEC](https://www.ecuadorencifras.gob.ec/tecnologias-de-la-informacion-y-comunicacion-tic/) | Microdatos reales de uso de internet, smartphone, computadora, habilidades digitales y barreras en Ecuador. |
| **Banco Mundial — Global Findex + WDI** | `worldbank/global_findex_ecuador.json`<br>`worldbank/ecuador_wdi_findex.json` | 45 + 125 registros | [World Bank API (`ECU`)](https://api.worldbank.org/v2/country/ECU/indicator/FX.OWN.TOTL.ZS?format=json) | Inclusión financiera oficial (2011–2024) desagregada por sexo, edad, educación e ingreso. |
| **Quito Cómo Vamos (2026)** | `qcv/PPT_QCV_2026.pdf` | 2.2 MB | [Quito Cómo Vamos](https://quitocomovamos.org/wp-content/uploads/2026/10/PPT_QCV_2026.pdf) | Encuesta de percepción ciudadana de Quito (2026). |

---

## 2. Qué nos puede faltar a futuro (Fuentes Pendientes o Bloqueadas)

1. **Datos Abiertos Ecuador (`https://www.datosabiertos.gob.ec/`):**
   - *Bloqueo:* Firewall **Check Point CloudGuard WAF** bloquea descargas automatizadas desde servidor.
   - *Qué hay ahí si se necesita luego (descarga manual desde navegador):*
     - **ARCOTEL histórico cantonal/provincial:** [Tecnología y Telecomunicaciones](https://www.datosabiertos.gob.ec/dataset/?groups=tecnologia-y-telecomunicaciones) (internet fijo y líneas móviles desagregadas por provincia/cantón, ya que el PDF mensual solo trae totales nacionales y densidad provincial).
     - **ANT Parque Automotor total:** [Transporte](https://www.datosabiertos.gob.ec/dataset/?groups=trans) (vehículos totales matriculados, no solo nuevos).
     - **CNEL EP Facturación Eléctrica:** [Facturación Energía CNEL](https://www.datosabiertos.gob.ec/dataset/facturacion-venta-de-energia-en-mwh-y-usd) (proxy de actividad comercial en la Costa).
2. **SEPS (Cooperativas de Ahorro y Crédito — `https://estadisticas.seps.gob.ec/`):**
   - *Estado:* Timeout desde IP de nube. Alternativa: descargar boletines mensuales SFPS manualmente desde navegador si en Fase 2/3 se requiere morosidad de cooperativas (Segmentos 1–5).
3. **Encuestas Likert puras (1–5) adicionales para Ground Truth:**
   - **LAPOP Barómetro de las Américas (Ecuador):** [Data Playground](https://www.vanderbilt.edu/cgd/data-playground/) y [Informe 2026 PDF](https://cdn.vanderbilt.edu/vu-wpfsx/wp-content/uploads/sites/157/2026/09/AAFF_LAPOP2026_2SET_HIGH.pdf).
   - **Latinobarómetro (Ecuador):** [Portal Latinobarómetro](https://www.latinobarometro.org/latContents.jsp).
4. **Fricciones adicionales (Fase 2):**
   - Reseñas de *SRI Móvil*, *IESS*, *CNT*, *InDrive/Uber* vía `google-play-scraper`.
   - Hilos de `r/ecuador` y tarifarios públicos bancarios (costos de transferencia interbancaria/retiros).
5. **Microdatos completos opcionales (no bajados por peso, ya cubiertos en tabulados):**
   - INEC REEM 2025 completo (`DATOS_ABIERTOS_REEM_2025.zip`, ~679 MB).
   - INEC ENIGHUR 2024–2025 completo (`DATOS_ABIERTOS_ENIGHUR_v1.zip`, ~259 MB).
6. **LOTAIP (Ley Orgánica de Transparencia y Acceso a la Información Pública):**
   - Reportes mensuales de transparencia activa de instituciones públicas y GADs municipales (literales de remuneraciones, presupuestos, contratos públicos, tarifarios y servicios institucionales) para enriquecer salarios públicos reales, gasto local por cantón o compras públicas B2G/B2B en fases posteriores.
7. **Precios de vivienda, arriendos y terrenos (Mercado inmobiliario — Fase 2/3):**
   - Portales inmobiliarios locales (*Plusvalía*, *Properati*, *Mercado Libre Inmuebles Ecuador*), catastros municipales (avalúo por m² en GADs como Quito/Guayaquil) y estadísticas de crédito hipotecario (**BIESS / BCE**) para ajustar el costo real de hábitat por zona/parroquia.
8. **Mercados de bienes y mercado de valores (desde celulares hasta acciones — Fase 2/3):**
   - *Bienes de consumo y tecnología (celulares, electrodomésticos, planes):* Precios de referencia y cuotas en *Mercado Libre Ecuador*, retail local (*Comandato*, *Créditos Económicos*, *De Prati*) y operadoras (*Claro*, *Movistar*, *CNT*) para calibrar sensibilidad al precio y capacidad de endeudamiento en consumo.
   - *Mercado de valores y acciones de empresas:* **Bolsa de Valores de Quito (BVQ)** y **Bolsa de Valores de Guayaquil (BVG)** (boletines de negociación, emisores, obligaciones, papel comercial y acciones) + **Superintendencia de Compañías (Supercias)** para productos de inversión o análisis corporativo.
9. **SENESCYT — Educación Superior y Títulos Registrados (Fase 2/3):**
   - Estadísticas de matrícula, graduados y títulos registrados por **carrera/campo de estudio específico** (CINE/campo amplio y detallado), universidad y provincia, para complementar los niveles educativos generales del INEC cuando se simulen productos dirigidos a gremios o nichos profesionales específicos.

---

## 3. Plan de Búsqueda, Reconstrucción y Pivote (Si fallamos y volvemos a este punto)

### Arquitectura de Ingesta: Batch (Local) vs. Live (Bajo Demanda)
- **Capa Batch (ya descargada en `data/raw/` -> `DuckDB/Parquet`):** Datos estructurales y pesados de actualización lenta (Censo 2022, ENEMDU, ENIGHUR, Canasta Básica, IPC, REEM, SRI, BCE, ARCOTEL, Superbancos, OSM, Global Findex). Se limpian una sola vez para muestrear en milisegundos.
- **Capa Live (consultada al vuelo por el motor según el producto evaluado):** Competidores directos, precios/modelos *freemium* y reseñas recientes 1–3★ en Ecuador (`google-play-scraper`), más precios de mercado de referencia (retail / SERCOP / web) cuando se simula una categoría nueva.

### A. Si se pierde `data/raw/` (Reconstrucción rápida)
1. **INEC (ENEMDU, TIC, Canasta, Censo 2022 Cantón/Sector, ENIGHUR tabulados, REEM tabulados):** Descargables directo con `curl` desde `ecuadorencifras.gob.ec` (sin WAF).
2. **SRI + BCE + ARCOTEL + OSM + World Bank:** Descargables directo con `curl` / `gdown` / REST API.
3. **Superintendencia de Bancos Power BI:** Re-ejecutar extracción con Playwright (`.venv/bin/python` + `playwright`) sobre el enlace Power BI.
4. **Google Play Fricciones:** Re-ejecutar `google-play-scraper` (`country="ec"`).

### B. Plan de Pivote si la Fase 1 falla en validación (Distancia de Wasserstein alta, $W_1 > 0.45$)
Si al comparar nuestro motor SSR contra el *Ground Truth* la distribución simulada se aleja demasiado de la encuesta real:
1. **Revisar primero el mapeo de presupuesto y NSE:** Verificar que el LLM esté recibiendo la restricción de **ingreso disponible real** (Ingreso ENEMDU − Canasta Básica) y el **Score NSE INEC**, no solo etiquetas abstractas.
2. **Calibrar frases ancla y normalización:** Probar al menos 4–6 `AnchorSet` en español ecuatoriano neutro, comparar `minmax` vs. `softmax` (variando temperatura $\tau \in [0.05, 0.3]$) y cambiar el modelo de embeddings multilingüe (ej. `paraphrase-multilingual-mpnet-base-v2` o `intfloat/multilingual-e5-base`).
3. **Cambiar el *Ground Truth* de prueba:** Si una pregunta binaria/categórica (como `ENEMDU-TIC`) requiere mapeo a escala Likert, pivotar a preguntas nativas de escala 1–5 de **LAPOP** o **Latinobarómetro** (donde el soporte `[1,2,3,4,5]` es exacto sin recodificación).
4. **Reducir alcance geográfico inicial:** Validar primero solo en **Quito (`1701`) + Guayaquil (`0901`)** (donde ENEMDU, Canasta Básica, QCV y reseñas tienen máxima densidad) antes de extrapolar a los 221 cantones.
