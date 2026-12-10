"""Silver -> Gold ETL pipeline and DuckDB analytical warehouse."""

from pathlib import Path

import duckdb
import fastexcel
import polars as pl

from ssr_ec.config import settings

# Self-represented cities in INEC CFBC mapped to 4-digit DPA canton_id
CITY_TO_CANTON: dict[str, str] = {
    "Cuenca": "0101",
    "Machala": "0701",
    "Esmeraldas": "0801",
    "Guayaquil": "0901",
    "Loja": "1101",
    "Manta": "1308",
    "Quito": "1701",
    "Ambato": "1801",
    "Santo Domingo": "2301",
}

COSTA_PROVINCES = {"07", "08", "09", "12", "13", "23", "24"}
SIERRA_PROVINCES = {"01", "02", "03", "04", "05", "06", "10", "11", "17", "18"}


def parse_canasta_dominios(canasta_xlsx: Path) -> dict[str, float]:
    """Extract latest CFBC total monthly household cost (USD) by domain."""
    xl = fastexcel.read_excel(str(canasta_xlsx))
    df = xl.load_sheet("2.Costo_dominios", header_row=None).to_polars()

    headers = df.row(6)
    costs = df.row(7)
    domain_costs: dict[str, float] = {}
    for col_idx, name in enumerate(headers):
        if col_idx >= 3 and isinstance(name, str) and costs[col_idx] is not None:
            domain_costs[name.strip()] = float(costs[col_idx])
    return domain_costs


def build_canton_metrics(
    dim_canton: pl.DataFrame,
    domain_costs: dict[str, float],
    sri_vehiculos_csv: Path,
    bce_remesas_csv: Path,
) -> pl.DataFrame:
    """Enrich DPA cantons with CFBC cost of living, SRI vehicle wealth, and BCE remittances."""
    costa_cost = domain_costs["Región Costa"]
    sierra_cost = domain_costs["Región Sierra"]
    nacional_cost = domain_costs["Nacional"]

    canton_cost_rows = []
    for row in dim_canton.iter_rows(named=True):
        cid = str(row["canton_id"])
        prov = str(row["provincia_id"])
        city_match = next((c_name for c_name, c_id in CITY_TO_CANTON.items() if c_id == cid), None)
        if city_match and city_match in domain_costs:
            cfbc = domain_costs[city_match]
        elif prov in COSTA_PROVINCES:
            cfbc = costa_cost
        elif prov in SIERRA_PROVINCES:
            cfbc = sierra_cost
        else:
            cfbc = nacional_cost
        canton_cost_rows.append(
            {
                "canton_id": cid,
                "cfbc_hogar_usd": round(cfbc, 2),
                "cfbc_per_capita_usd": round(cfbc / 4.0, 2),
            }
        )

    df_cfbc = pl.DataFrame(canton_cost_rows)

    # SRI Vehiculos Nuevos 2025 (median vehicle valuation & count per canton)
    df_sri = (
        pl.read_csv(
            sri_vehiculos_csv,
            separator=";",
            encoding="latin1",
            columns=["CANTÓN", "AVALUO"],
            infer_schema_length=0,
        )
        .with_columns(
            pl.col("CANTÓN").str.strip_chars().str.zfill(5).str.slice(1, 4).alias("canton_id"),
            pl.col("AVALUO").str.replace(",", ".").cast(pl.Float64, strict=False).alias("avaluo"),
        )
        .filter(pl.col("avaluo").is_not_null() & (pl.col("avaluo") > 0))
        .group_by("canton_id")
        .agg(
            pl.len().alias("vehiculos_nuevos_2025"),
            pl.col("avaluo").median().round(2).alias("vehiculo_avaluo_mediano_usd"),
        )
    )

    # BCE Remesas (received remittances per canton)
    df_bce = (
        pl.read_csv(
            bce_remesas_csv,
            separator="|",
            columns=["descr_tipo_transaccion", "cod_canton", "monto_USD", "numero_giros"],
            infer_schema_length=0,
        )
        .filter(pl.col("descr_tipo_transaccion") == "RECIBIDAS")
        .with_columns(
            pl.col("cod_canton").str.strip_chars().str.zfill(4).alias("canton_id"),
            pl.col("monto_USD").str.replace(",", ".").cast(pl.Float64, strict=False).alias("monto"),
            pl.col("numero_giros").cast(pl.Int64, strict=False).alias("giros"),
        )
        .group_by("canton_id")
        .agg(
            pl.col("monto").sum().round(2).alias("remesas_recibidas_usd"),
            pl.col("giros").sum().alias("remesas_giros_recibidos"),
        )
    )

    return (
        dim_canton.join(df_cfbc, on="canton_id", how="left")
        .join(df_sri, on="canton_id", how="left")
        .join(df_bce, on="canton_id", how="left")
        .with_columns(
            pl.col("vehiculos_nuevos_2025").fill_null(0),
            pl.col("remesas_recibidas_usd").fill_null(0.0),
            pl.col("remesas_giros_recibidos").fill_null(0),
        )
    )


def build_gold_personas(
    enemdu: pl.DataFrame,
    canton_metrics: pl.DataFrame,
) -> pl.DataFrame:
    """Join ENEMDU persons with canton cost-of-living to derive discretionary budget."""
    joined = enemdu.join(
        canton_metrics.select(
            "canton_id",
            "canton_nombre",
            "provincia",
            "cfbc_hogar_usd",
            "cfbc_per_capita_usd",
            "vehiculo_avaluo_mediano_usd",
        ),
        on="canton_id",
        how="left",
    )

    # Fallback national cost if canton_id was unassigned
    med_val = canton_metrics["cfbc_per_capita_usd"].median()
    fallback_pc = float(med_val) if isinstance(med_val, int | float) else 209.34

    return (
        joined.with_columns(
            pl.col("canton_nombre").fill_null("NO_ASIGNADO"),
            pl.col("provincia").fill_null("NO_ASIGNADO"),
            pl.col("cfbc_per_capita_usd").fill_null(fallback_pc),
        )
        .with_columns(
            (pl.col("ingpc") - pl.col("cfbc_per_capita_usd"))
            .round(2)
            .alias("ingreso_disponible_pc_usd"),
            pl.when(pl.col("edad") < 18)
            .then(pl.lit("menor_18"))
            .when(pl.col("edad") <= 29)
            .then(pl.lit("18_29"))
            .when(pl.col("edad") <= 44)
            .then(pl.lit("30_44"))
            .when(pl.col("edad") <= 64)
            .then(pl.lit("45_64"))
            .otherwise(pl.lit("65_mas"))
            .alias("grupo_edad"),
        )
        .with_columns(
            pl.when(pl.col("ingreso_disponible_pc_usd").is_null())
            .then(pl.lit("Sin_Dato"))
            .when(pl.col("ingreso_disponible_pc_usd") < 0)
            .then(pl.lit("Deficitario"))
            .when(pl.col("ingreso_disponible_pc_usd") < 150)
            .then(pl.lit("Ajustado"))
            .when(pl.col("ingreso_disponible_pc_usd") < 450)
            .then(pl.lit("Medio"))
            .otherwise(pl.lit("Holgado"))
            .alias("presupuesto_tier"),
        )
    )


def validate_gold_gates(
    enemdu: pl.DataFrame,
    canton_metrics: pl.DataFrame,
    gold_personas: pl.DataFrame,
) -> dict[str, float | int]:
    """Validate Gold layer invariants before writing DuckDB."""
    assert gold_personas.height == enemdu.height, "Row count mismatch in gold_personas"
    assert canton_metrics.filter(pl.col("cfbc_hogar_usd").is_null()).height == 0
    bad_cfbc = canton_metrics.filter(~pl.col("cfbc_hogar_usd").is_between(700.0, 1000.0)).height
    assert bad_cfbc == 0, f"Out-of-range CFBC values: {bad_cfbc}"

    fexp_gold = float(gold_personas["fexp"].sum() or 0.0)
    fexp_silver = float(enemdu["fexp"].sum() or 0.0)
    assert abs(fexp_gold - fexp_silver) < 1e-3, "fexp sum changed during Gold join"

    return {
        "canton_metrics_rows": canton_metrics.height,
        "gold_personas_rows": gold_personas.height,
        "fexp_sum": round(fexp_gold, 2),
        "deficitario_count": gold_personas.filter(
            pl.col("presupuesto_tier") == "Deficitario"
        ).height,
        "holgado_count": gold_personas.filter(pl.col("presupuesto_tier") == "Holgado").height,
    }


def run_gold_pipeline() -> dict[str, float | int]:
    """Build Gold Parquet files and register analytical tables in DuckDB."""
    silver_dir = settings.data_silver_dir
    gold_dir = settings.data_gold_dir
    gold_dir.mkdir(parents=True, exist_ok=True)

    dim_canton = pl.read_parquet(silver_dir / "dim_canton.parquet")
    enemdu = pl.read_parquet(silver_dir / "enemdu_personas.parquet")

    domain_costs = parse_canasta_dominios(
        settings.data_raw_dir / "inec" / "canasta_basica_2026_10.xlsx"
    )
    canton_metrics = build_canton_metrics(
        dim_canton=dim_canton,
        domain_costs=domain_costs,
        sri_vehiculos_csv=settings.data_raw_dir / "sri" / "SRI_Vehiculos_Nuevos_2025.csv",
        bce_remesas_csv=settings.data_raw_dir / "bce" / "BDD_Remesas_de_trabajadores.csv",
    )
    gold_personas = build_gold_personas(enemdu, canton_metrics)

    metrics = validate_gold_gates(enemdu, canton_metrics, gold_personas)

    canton_path = gold_dir / "dim_canton_metrics.parquet"
    personas_path = gold_dir / "gold_personas.parquet"
    fricciones_path = silver_dir / "fricciones_ec.parquet"

    canton_metrics.write_parquet(canton_path)
    gold_personas.write_parquet(personas_path)

    db_path = gold_dir / "ssr_ec.duckdb"
    con = duckdb.connect(str(db_path))
    con.execute(
        f"CREATE OR REPLACE TABLE dim_canton_metrics AS SELECT * FROM read_parquet('{canton_path}')"
    )
    con.execute(
        f"CREATE OR REPLACE TABLE gold_personas AS SELECT * FROM read_parquet('{personas_path}')"
    )
    con.execute(
        f"CREATE OR REPLACE TABLE fricciones_ec AS SELECT * FROM read_parquet('{fricciones_path}')"
    )
    con.close()

    return metrics


if __name__ == "__main__":
    summary = run_gold_pipeline()
    print("Gold ETL passed all Data Quality Gates:", summary)
