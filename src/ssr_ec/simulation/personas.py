"""Persona prompt builder and lightweight local friction RAG."""

from pathlib import Path

import numpy as np
import polars as pl
from numpy.typing import NDArray
from sentence_transformers import SentenceTransformer

SEXO_MAP = {1: "hombre", 2: "mujer"}
AREA_MAP = {1: "urbana", 2: "rural"}
EDUC_MAP = {
    1: "sin instrucción",
    2: "centro de alfabetización",
    4: "primaria",
    5: "educación básica",
    6: "secundaria / bachillerato",
    7: "educación media",
    8: "superior no universitario",
    9: "universitario",
    10: "posgrado",
}
SECTOR_MAP = {
    1: "sector formal",
    2: "sector informal",
    3: "empleo doméstico",
    4: "no clasificado",
}

SYSTEM_PROMPT_EC = (
    "Eres un ciudadano real en Ecuador. Responde en 2 a 4 oraciones cortas, "
    "con tono natural y honesto según tu bolsillo. "
    "Si mencionas marcas, comercios o servicios para comparar, cita solo opciones "
    "disponibles en Ecuador y evita servicios exclusivos de otros países. "
    "NO des puntajes del 1 al 5; solo explica si lo usarías o pagarías y por qué."
)


class FrictionRetriever:
    """Retrieve top-k real Ecuadorian app complaints relevant to a product concept."""

    def __init__(self, fricciones_df: pl.DataFrame, model: SentenceTransformer) -> None:
        self.texts: list[str] = fricciones_df["texto"].to_list()
        self.apps: list[str] = fricciones_df["app"].to_list()
        self.model = model
        self._embs: NDArray[np.float64] = np.asarray(
            self.model.encode(self.texts, normalize_embeddings=True, convert_to_numpy=True),
            dtype=np.float64,
        )

    @classmethod
    def from_parquet(cls, path: Path, model: SentenceTransformer) -> "FrictionRetriever":
        df = pl.read_parquet(path)
        return cls(df, model)

    def retrieve(self, query: str, top_k: int = 2, min_score: float = 0.30) -> list[str]:
        if not self.texts or top_k <= 0:
            return []
        q_emb = np.asarray(
            self.model.encode([query], normalize_embeddings=True, convert_to_numpy=True),
            dtype=np.float64,
        )[0]
        scores = self._embs @ q_emb
        top_idx = np.argsort(scores)[::-1][:top_k]
        return [
            f"[{self.apps[int(i)]}] {self.texts[int(i)][:180]}"
            for i in top_idx
            if float(scores[int(i)]) >= min_score
        ]


def format_persona_prompt(
    row: dict[str, object],
    concept: str,
    frictions: list[str] | None = None,
) -> str:
    """Build a compact, token-efficient Ecuadorian persona prompt."""
    sexo = SEXO_MAP.get(_as_int(row.get("sexo")), "persona")
    edad = _as_int(row.get("edad")) or 30
    area = AREA_MAP.get(_as_int(row.get("area")), "urbana")
    canton = str(row.get("canton_nombre") or "Ecuador")
    provincia = str(row.get("provincia") or "")
    educ = EDUC_MAP.get(_as_int(row.get("nivel_educativo")), "educación general")
    sector = SECTOR_MAP.get(_as_int(row.get("sector_empleo")), "sin empleo fijo")
    tier = str(row.get("presupuesto_tier") or "Ajustado")
    ingpc = row.get("ingpc")
    disp = row.get("ingreso_disponible_pc_usd")

    budget_line = f"Presupuesto: {tier}"
    if isinstance(ingpc, int | float):
        budget_line += f" (ingreso hogar per cápita ${ingpc:.0f}/mes"
        if isinstance(disp, int | float):
            sign = "+" if disp >= 0 else ""
            budget_line += f", margen sobre canasta básica: {sign}${disp:.0f}/mes"
        budget_line += ")"

    friction_block = ""
    if frictions:
        joined = " | ".join(frictions)
        friction_block = f"\nQuejas reales que escuchas en tu entorno en Ecuador: {joined}"

    return (
        f"Perfil: {sexo} de {edad} años, zona {area} de {canton} ({provincia}). "
        f"Educación: {educ}. Situación: {sector}. {budget_line}.{friction_block}\n\n"
        f"Concepto a evaluar: {concept}\n"
        "¿Qué opinas? ¿Lo usarías o pagarías por esto? Responde natural y directo:"
    )


def _as_int(val: object) -> int:
    if isinstance(val, int):
        return val
    if isinstance(val, float):
        return int(val)
    return 0
