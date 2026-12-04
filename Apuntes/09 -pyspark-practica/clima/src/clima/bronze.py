"""Capa bronze: guarda los CSV crudos en Parquet, con tipos.

En cada corrida lee todos los CSV de data/raw y reescribe bronze completa.
La limpieza (filas inválidas, pronóstico, duplicados) es trabajo de silver.
"""

from pathlib import Path

from pyspark.sql import DataFrame, SparkSession
from pyspark.sql import functions as F

from clima.constants import BRONZE_DIR, RAW_DIR
from clima.spark import get_spark

# Schema de los CSV crudos, escrito a mano: nombre y tipo de cada columna.
# Si un valor no se puede convertir (por ejemplo "abc" en una temperatura),
# Spark lo deja nulo y sigue (modo PERMISSIVE, el que viene por defecto).
RAW_SCHEMA = """
    ciudad STRING,
    latitud DOUBLE,
    longitud DOUBLE,
    hora TIMESTAMP,
    temperatura_c DOUBLE,
    humedad_pct DOUBLE,
    precipitacion_mm DOUBLE,
    viento_kmh DOUBLE,
    consultado TIMESTAMP
"""


def leer_csv(spark: SparkSession, carpeta: str | Path) -> DataFrame:
    """Lee todos los CSV de la carpeta con RAW_SCHEMA.

    Con un schema explícito, Spark no tiene que recorrer los datos para
    adivinar los tipos (como haría con inferSchema). También agrega de qué
    archivo vino cada fila: `_metadata` es una columna oculta que Spark
    agrega al leer archivos.
    """
    return (
        spark.read.option("header", True)
        .schema(RAW_SCHEMA)
        .csv(str(carpeta))
        .withColumn("source_file", F.col("_metadata.file_name"))
    )


def main() -> None:
    """Lee los CSV crudos y los guarda en bronze."""
    spark = get_spark("clima-bronze")

    bronze = leer_csv(spark, RAW_DIR)

    bronze.write.mode("overwrite").parquet(str(BRONZE_DIR))  # action: acá se ejecuta
    print(f"Bronze: {bronze.count()} filas en {BRONZE_DIR}")
