"""Tests de la limpieza en silver."""

from pathlib import Path

from pyspark.sql import DataFrame, SparkSession

from clima.bronze import leer_csv
from clima.silver import limpiar

ENCABEZADO = "ciudad,latitud,longitud,hora,temperatura_c,humedad_pct,precipitacion_mm,viento_kmh,consultado"

# Consulta de las 09:00 (hora argentina).
A_CSV = """
 Rosario ,-32.9,-60.6,2026-11-25T08:00,21.5,70,0.0,10,2026-11-25T09:00:00
Córdoba,-31.4,-64.1,2026-11-25T08:00,,55,0.0,7,2026-11-25T09:00:00
Córdoba,-31.4,-64.1,2026-11-25T09:00,abc,55,0.0,7,2026-11-25T09:00:00
Córdoba,-31.4,-64.1,2026-11-25T07:00,19.0,55,0.0,7,2026-11-25T09:00:00
"""  # Rosario con espacios, Córdoba sin temperatura, con temperatura inválida y una válida

# Consulta de las 12:00 (hora argentina).
B_CSV = """
Rosario,-32.9,-60.6,2026-11-25T08:00,21.8,70,0.4,10,2026-11-25T12:00:00
Rosario,-32.9,-60.6,2026-11-25T23:00,25.0,60,0.0,12,2026-11-25T12:00:00
"""  # misma hora que en a.csv (consulta más nueva) y una hora de pronóstico


def _silver(spark: SparkSession, tmp_path: Path) -> DataFrame:
    """Escribe los CSV de ejemplo, los lee como bronze y los limpia."""
    (tmp_path / "a.csv").write_text(ENCABEZADO + A_CSV, encoding="utf-8")
    (tmp_path / "b.csv").write_text(ENCABEZADO + B_CSV, encoding="utf-8")
    return limpiar(leer_csv(spark, tmp_path))


def test_bronze_lee_con_tipos(spark: SparkSession, tmp_path: Path) -> None:
    (tmp_path / "a.csv").write_text(ENCABEZADO + A_CSV, encoding="utf-8")
    bronze = leer_csv(spark, tmp_path)
    tipos = dict(bronze.dtypes)
    assert tipos["temperatura_c"] == "double"
    assert tipos["hora"] == "timestamp"
    assert tipos["consultado"] == "timestamp"
    # "abc" no se puede convertir a DOUBLE: queda nulo
    abc = bronze.filter("ciudad = 'Córdoba' AND hour(hora) = 9").first()
    assert abc is not None
    assert abc["temperatura_c"] is None


def test_limpia_y_descarta_filas_invalidas(spark: SparkSession, tmp_path: Path) -> None:
    filas = _silver(spark, tmp_path).orderBy("ciudad", "hora").collect()
    # sin nulos, sin "abc", sin pronóstico, y "Rosario" sin espacios
    assert [f["ciudad"] for f in filas] == ["Córdoba", "Rosario"]


def test_deduplica_quedandose_con_la_ultima_consulta(
    spark: SparkSession, tmp_path: Path
) -> None:
    rosario = _silver(spark, tmp_path).filter("ciudad = 'Rosario'").collect()
    assert len(rosario) == 1
    assert rosario[0]["source_file"] == "b.csv"
    assert rosario[0]["temperatura_c"] == 21.8
    assert rosario[0]["llovio"] is True
