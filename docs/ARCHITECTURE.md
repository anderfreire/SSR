# Arquitectura y Diseño Técnico — SSR-EC

Este documento define las fuentes de datos, el diseño en capas y la formulación matemática del motor **SSR-EC**.

---

## 1. Arquitectura de Datos en 4 Capas

El sistema utiliza **Polars** para limpieza/transformación eficiente en memoria y **DuckDB** sobre archivos **Parquet** como almacén analítico local. La llave geográfica estándar de cruce es el código DPA de cantón del INEC (`canton_id`, 4 dígitos, ej. `1701` Quito, `0901` Guayaquil).

### Capa 1 — Demografía, Presupuesto y Activos (Consumidor B2C)
- **ENEMDU (INEC):** Encuesta trimestral de empleo, desempleo y subempleo. Aporta demografía, condición laboral (formal/informal), ingreso laboral, tenencia de internet/bienes y factor de expansión (`fexp`) para muestreo estratificado proporcional. *(Fuente principal en Fase 1)*.
- **Canasta Familiar Básica y Vital (INEC):** Costo mensual de vida por ciudad/región para derivar **ingreso discrecional real** (evita el sesgo de "billetera infinita"). *(Fase 1)*.
- **Parque Automotor / Matriculación (ANT / SRI):** Vehículos matriculados por cantón, clase (auto, camioneta, moto, comercial) y antigüedad como proxy objetivo de poder adquisitivo y movilidad. *(Fase 2)*.
- **Censo 2022, ENIGHUR, ARCOTEL y BCE:** Expansión demográfica de alta granularidad, estructura de gasto, penetración móvil prepago/pospago y remesas provinciales. *(Fase 2+)*.

### Capa 2 — Tejido Empresarial B2B *(Fase 3)*
- **DIEE (INEC):** Directorio de Empresas y Establecimientos por cantón, código **CIIU**, tamaño, empleados y ventas.
- **Catastro RUC / RIMPE (SRI):** Distribución real de contribuyentes (*RIMPE Negocio Popular*, *RIMPE Emprendedor*, *Régimen General*).
- **Superintendencia de Compañías (Supercias):** Estados financieros públicos para estimar márgenes operativos y capacidad de gasto por sector CIIU.

### Capa 3 — Psicografía, Jerga y Fricciones Reales (RAG) *(Fase 2)*
- **Google Play / App Store (filtro Ecuador):** Reseñas de 1 a 3 estrellas de aplicaciones locales (*Deuna, peiGo, Banco Pichincha, Banco Guayaquil, SRI Móvil, IESS, PedidosYa*).
- **Comunidades y tarifarios locales:** Hilos de `r/ecuador` y tarifarios bancarios públicos (costos de transferencia, comisiones).
- Cada fricción se almacena con su vector precalculado para inyectarse por similitud semántica en el prompt del agente según el concepto evaluado.

### Capa 4 — Calibración y Ground Truth *(Fase 1)*
- **Encuestas abiertas reales:** Microdatos públicos de Ecuador (ej. módulo TIC del INEC, Latinobarómetro, LAPOP o Global Findex) con distribuciones reales en escala Likert (1 a 5).
- Sirven para calibrar las frases ancla y medir la fidelidad estadística del motor antes de simular productos nuevos.

---

## 2. Núcleo Matemático SSR (Semantic Similarity Rating)

En lugar de solicitar un puntaje numérico al LLM, se ejecuta el siguiente flujo:

1. **Generación de respuesta libre:** El agente (perfil socioeconómico + restricción presupuestaria + fricción RAG) responde en texto natural $r$ ante el concepto evaluado.
2. **Embeddings normalizados ($L_2 = 1$):** Se calcula el vector $e(r) \in \mathbb{R}^d$ usando `sentence-transformers` en CPU.
3. **Conjuntos de frases ancla:** Se definen $M \ge 3$ conjuntos de 5 frases ancla $A_m = \{a_{m,1}, \dots, a_{m,5}\}$ en español neutro/ecuatoriano que representan la escala Likert $k \in \{1, 2, 3, 4, 5\}$. Promediar múltiples conjuntos reduce la sensibilidad al fraseo exacto.
4. **Similitud del coseno y normalización a probabilidad:**
   $$s_{m,k} = e(r) \cdot e(a_{m,k})$$
   En la formulación base SSR (*min-max shift*):
   $$p_{m,k} = \frac{s_{m,k} - \min_{j} s_{m,j}}{\sum_{j=1}^{5} (s_{m,j} - \min_{l} s_{m,l})}$$
   *(También se soporta `softmax` con temperatura $\tau$ como hiperparámetro de calibración).*
   Finalmente se promedia entre los $M$ conjuntos: $p_k = \frac{1}{M} \sum_{m=1}^{M} p_{m,k}$.
5. **Métricas de Validación:**
   - **Distancia de Wasserstein-1:** Compara la distribución agregada simulada $\bar{p}^{\text{sim}}$ contra la distribución real $\bar{p}^{\text{real}}$ sobre el soporte $[1, 2, 3, 4, 5]$.
   - **Correlación de Pearson ($r$):** Evalúa si las medias simuladas mantienen el ordenamiento relativo correcto entre distintos segmentos o preguntas.

---

## 3. Criterios de Éxito del MVP (Fase 1)

- Pipeline reproducible de punta a punta con `uv` + `Polars` + `DuckDB` sin requerir GPU.
- Comparación documentada en el repositorio entre:
  - **Baseline:** LLM sin perfil socioeconómico ni SSR (calificación directa 1–5).
  - **SSR-EC:** Perfiles estratificados ENEMDU + Canasta Básica + proyección SSR.
- Reporte cuantitativo de Distancia de Wasserstein y correlación contra la encuesta *Ground Truth* seleccionada.
