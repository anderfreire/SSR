"""Bronze -> Silver ETL pipeline with automated Data Quality Gates."""

import io
import json
import zipfile
from pathlib import Path

import fastexcel
import polars as pl

from ssr_ec.config import settings


def clean_dpa_cantons(dpa_xlsx_path: Path) -> pl.DataFrame:
    """Build clean 4-digit DPA canton dimension from ecu_admin_boundaries.xlsx."""
    xl = fastexcel.read_excel(str(dpa_xlsx_path))
    df = xl.load_sheet("ecu_admin2").to_polars()

    clean = (
        df.select(
            pl.col("adm2_srcid")
            .cast(pl.Utf8)
            .str.replace("EC", "")
            .str.zfill(4)
            .alias("canton_id"),
            pl.col("adm2_name").cast(pl.Utf8).alias("canton_nombre"),
            pl.col("adm1_name").cast(pl.Utf8).alias("provincia"),
            pl.col("adm1_srcid")
            .cast(pl.Utf8)
            .str.replace("EC", "")
            .str.zfill(2)
            .alias("provincia_id"),
        )
        .unique(subset=["canton_id"])
        .sort("canton_id")
    )

    unassigned = pl.DataFrame(
        {
            "canton_id": ["9999"],
            "canton_nombre": ["NO_ASIGNADO"],
            "provincia": ["NO_ASIGNADO"],
            "provincia_id": ["99"],
        }
    )
    return pl.concat([clean, unassigned], how="vertical")


def clean_enemdu_personas(enemdu_zip_path: Path) -> pl.DataFrame:
    """Clean ENEMDU persona CSV: fix comma decimals, INEC sentinels, and canton_id."""
    with zipfile.ZipFile(enemdu_zip_path) as zf:
        raw_bytes = zf.read("enemdu_persona_2026_05.csv")

    df = pl.read_csv(io.BytesIO(raw_bytes), separator=";", infer_schema_length=0)

    # Strip UTF-8 BOM from first column if present
    rename_map = {c: c.lstrip("\ufeff") for c in df.columns if c.startswith("\ufeff")}
    if rename_map:
        df = df.rename(rename_map)

    def _clean_float(col_name: str) -> pl.Expr:
        return (
            pl.col(col_name)
            .str.strip_chars()
            .replace("", None)
            .str.replace(",", ".")
            .cast(pl.Float64, strict=False)
        )

    def _clean_int(col_name: str) -> pl.Expr:
        return pl.col(col_name).str.strip_chars().replace("", None).cast(pl.Int32, strict=False)

    ingrl_raw = _clean_float("ingrl")
    ingpc_raw = _clean_float("ingpc")

    return df.select(
        pl.col("ciudad").str.strip_chars().str.zfill(6).str.slice(0, 4).alias("canton_id"),
        _clean_int("area").alias("area"),
        _clean_int("p02").alias("sexo"),
        _clean_int("p03").alias("edad"),
        _clean_int("p10a").alias("nivel_educativo"),
        _clean_int("condact").alias("condact"),
        _clean_int("secemp").alias("sector_empleo"),
        _clean_int("grupo1").alias("grupo_ocupacion"),
        _clean_int("rama1").alias("rama_economica"),
        pl.when((ingrl_raw < 0) | (ingrl_raw >= 999999))
        .then(None)
        .otherwise(ingrl_raw)
        .alias("ingrl"),
        pl.when((ingpc_raw < 0) | (ingpc_raw >= 999999))
        .then(None)
        .otherwise(ingpc_raw)
        .alias("ingpc"),
        _clean_float("fexp").alias("fexp"),
    )


def clean_fricciones_playstore(playstore_dir: Path) -> pl.DataFrame:
    """Combine and deduplicate Ecuador Play Store 1-3 star reviews."""
    records: list[dict[str, object]] = []
    for json_file in sorted(playstore_dir.glob("fricciones_*.json")):
        with json_file.open(encoding="utf-8") as f:
            records.extend(json.load(f))

    if not records:
        raise FileNotFoundError(f"No fricciones_*.json found in {playstore_dir}")

    return (
        pl.DataFrame(records)
        .filter(pl.col("content").is_not_null() & (pl.col("content").str.len_chars() > 5))
        .filter(pl.col("score").is_between(1, 3))
        .unique(subset=["app_id", "content"])
        .select(
            pl.col("app").cast(pl.Utf8),
            pl.col("app_id").cast(pl.Utf8),
            pl.col("score").cast(pl.Int8),
            pl.col("at").cast(pl.Utf8).alias("fecha"),
            pl.col("content").cast(pl.Utf8).alias("texto"),
            pl.col("thumbsUp").cast(pl.Int32).alias("votos_utiles"),
        )
    )


def validate_silver_gates(
    dim_canton: pl.DataFrame,
    enemdu: pl.DataFrame,
    fricciones: pl.DataFrame,
) -> dict[str, float | int]:
    """Run automated Data Quality Gates; raise AssertionError on violation."""
    fexp_sum = float(enemdu["fexp"].sum() or 0.0)
    assert 17_500_000.0 <= fexp_sum <= 20_500_000.0, f"Unexpected fexp sum: {fexp_sum}"

    bad_ingrl = enemdu.filter((pl.col("ingrl") < 0) | (pl.col("ingrl") >= 999999)).height
    assert bad_ingrl == 0, f"Found {bad_ingrl} sentinel/negative ingrl rows"

    matched_cantons = enemdu.select("canton_id").unique().join(dim_canton, on="canton_id").height
    total_cantons = enemdu.select("canton_id").unique().height
    match_ratio = matched_cantons / max(total_cantons, 1)
    assert match_ratio >= 0.98, f"Low DPA match ratio: {match_ratio:.3f}"

    assert fricciones.height >= 700, f"Too few friction reviews: {fricciones.height}"
    bad_scores = fricciones.filter(~pl.col("score").is_between(1, 3)).height
    assert bad_scores == 0, f"Found {bad_scores} reviews outside 1-3 stars"

    return {
        "dim_canton_rows": dim_canton.height,
        "enemdu_rows": enemdu.height,
        "enemdu_fexp_sum": round(fexp_sum, 2),
        "enemdu_dpa_match_pct": round(match_ratio * 100, 2),
        "fricciones_rows": fricciones.height,
    }


def run_silver_pipeline() -> dict[str, float | int]:
    """Execute Bronze -> Silver ETL and persist clean Parquet tables."""
    silver_dir = settings.data_silver_dir
    silver_dir.mkdir(parents=True, exist_ok=True)

    dpa_path = settings.data_raw_dir / "inec_docs" / "ecu_admin_boundaries.xlsx"
    dim_canton = clean_dpa_cantons(dpa_path)
    enemdu = clean_enemdu_personas(settings.data_raw_dir / "inec" / "enemdu_2026_05_csv.zip")
    fricciones = clean_fricciones_playstore(settings.data_raw_dir / "playstore")

    metrics = validate_silver_gates(dim_canton, enemdu, fricciones)

    dim_canton.write_parquet(silver_dir / "dim_canton.parquet")
    enemdu.write_parquet(silver_dir / "enemdu_personas.parquet")
    fricciones.write_parquet(silver_dir / "fricciones_ec.parquet")
    return metrics


if __name__ == "__main__":
    summary = run_silver_pipeline()
    print("Silver ETL passed all Data Quality Gates:", summary)
