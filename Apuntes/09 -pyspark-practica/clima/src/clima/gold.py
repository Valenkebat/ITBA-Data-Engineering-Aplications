"""Capa gold: tablas agregadas a partir de silver, listas para consumir.

- clima_diario: una fila por ciudad y día.
- resumen_por_ciudad: una fila por ciudad, de todo el período.
"""

from pyspark.sql import DataFrame
from pyspark.sql import functions as F

from clima.constants import GOLD_DIR, SILVER_DIR
from clima.spark import get_spark


def clima_diario(silver: DataFrame) -> DataFrame:
    """Temperatura mínima, máxima y promedio, y lluvia total por ciudad y día."""
    return (
        silver.groupBy("ciudad", "fecha")
        .agg(
            F.round(F.min("temperatura_c"), 1).alias("temp_min"),
            F.round(F.max("temperatura_c"), 1).alias("temp_max"),
            F.round(F.avg("temperatura_c"), 1).alias("temp_promedio"),
            F.round(F.sum("precipitacion_mm"), 1).alias("precipitacion_mm"),
        )
        .orderBy("ciudad", "fecha")
    )


def resumen_por_ciudad(silver: DataFrame) -> DataFrame:
    """Temperaturas y lluvia de todo el período, por ciudad."""
    return (
        silver.groupBy("ciudad")
        .agg(
            F.round(F.avg("temperatura_c"), 1).alias("temp_promedio"),
            F.max("temperatura_c").alias("temp_maxima"),
            F.min("temperatura_c").alias("temp_minima"),
            F.round(F.sum("precipitacion_mm"), 1).alias("precipitacion_mm"),
            F.countDistinct("fecha").alias("dias"),
        )
        .orderBy(F.col("temp_promedio").desc())
    )


def main() -> None:
    """Lee silver, arma las tablas de gold, las guarda y las muestra."""
    spark = get_spark("clima-gold")

    silver = spark.read.parquet(str(SILVER_DIR))
    tablas = {
        "clima_diario": clima_diario(silver),
        "resumen_por_ciudad": resumen_por_ciudad(silver),
    }

    for nombre, df in tablas.items():
        # Las tablas son chicas: coalesce(1) deja cada una en un solo archivo.
        df.coalesce(1).write.mode("overwrite").parquet(str(GOLD_DIR / nombre))
        print(f"\n{nombre}:")
        df.show(truncate=False)