"""Tests de las agregaciones de gold."""

from datetime import date

from pyspark.sql import DataFrame, SparkSession

from clima.gold import clima_diario, resumen_por_ciudad

D1, D2 = date(2026, 11, 24), date(2026, 11, 25)


def _silver(spark: SparkSession) -> DataFrame:
    filas = [
        ("Rosario", D1, 20.0, 0.0),
        ("Rosario", D1, 30.0, 1.5),
        ("Rosario", D2, 28.0, 0.0),
        ("Ushuaia", D1, 5.0, 0.0),
        ("Ushuaia", D2, 31.0, 2.0),
    ]
    return spark.createDataFrame(
        filas, ["ciudad", "fecha", "temperatura_c", "precipitacion_mm"]
    )


def test_clima_diario(spark: SparkSession) -> None:
    diario = clima_diario(_silver(spark))
    fila = diario.filter("ciudad = 'Rosario' AND fecha = '2026-11-24'").first()
    assert diario.count() == 4  # 2 ciudades x 2 días
    assert fila is not None
    assert fila["temp_min"] == 20.0
    assert fila["temp_max"] == 30.0
    assert fila["temp_promedio"] == 25.0
    assert fila["precipitacion_mm"] == 1.5


def test_resumen_por_ciudad(spark: SparkSession) -> None:
    resumen = {f["ciudad"]: f for f in resumen_por_ciudad(_silver(spark)).collect()}
    assert resumen["Rosario"]["dias"] == 2
    assert resumen["Rosario"]["temp_maxima"] == 30.0
    assert resumen["Ushuaia"]["temp_minima"] == 5.0
    assert resumen["Ushuaia"]["precipitacion_mm"] == 2.0
