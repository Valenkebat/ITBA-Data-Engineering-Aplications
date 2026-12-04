"""Capa silver: limpia bronze y deja una fila por ciudad y hora.

En cada corrida lee bronze completa, la limpia y reescribe silver,
particionada en disco por fecha (una carpeta por día).
"""

from pyspark.sql import DataFrame, Window
from pyspark.sql import functions as F

from clima.constants import BRONZE_DIR, SILVER_DIR
from clima.spark import get_spark


def descartar_invalidas(df: DataFrame) -> DataFrame:
    """Saca los espacios de la ciudad y descarta filas sin ciudad, hora o temperatura.

    Los nulos pueden venir vacíos en el CSV o ser valores que bronze no pudo
    convertir a su tipo.
    """
    df = df.withColumn("ciudad", F.trim("ciudad"))
    return df.filter(
        (F.col("ciudad") != "")
        & F.col("hora").isNotNull()
        & F.col("temperatura_c").isNotNull()
    )


def descartar_pronostico(df: DataFrame) -> DataFrame:
    """Se queda con las horas que ya habían pasado cuando se consultó la API.

    La API devuelve horas pasadas (mediciones) y futuras (pronóstico).
    `hora` y `consultado` están las dos en hora argentina, así que se
    pueden comparar directamente.
    """
    return df.filter(F.col("hora") <= F.col("consultado"))


def deduplicar(df: DataFrame) -> DataFrame:
    """Deja una fila por ciudad y hora: la de la consulta más reciente.

    Cada consulta trae los últimos días, así que la misma ciudad y hora
    aparece en varios CSV. Numeramos las filas de cada (ciudad, hora) de la
    consulta más nueva a la más vieja y nos quedamos con la primera.
    """
    mas_nueva_primero = Window.partitionBy("ciudad", "hora").orderBy(
        F.col("consultado").desc()
    )
    df = df.withColumn("n", F.row_number().over(mas_nueva_primero))
    return df.filter(F.col("n") == 1).drop("n")


def agregar_columnas(df: DataFrame) -> DataFrame:
    """Agrega la fecha (para particionar) y si llovió en esa hora."""
    df = df.withColumn("fecha", F.to_date("hora"))
    return df.withColumn("llovio", F.col("precipitacion_mm") > 0)


def limpiar(bronze: DataFrame) -> DataFrame:
    """Aplica todos los pasos de silver, en orden.

    Son todas transformaciones (lazy): Spark solo arma el plan. Recién se
    ejecuta cuando main() llama a una action (el write).
    """
    return (
        bronze.transform(descartar_invalidas)
        .transform(descartar_pronostico)
        .transform(deduplicar)
        .transform(agregar_columnas)
    )


def main() -> None:
    """Lee bronze, lo limpia y lo guarda en silver."""
    spark = get_spark("clima-silver")

    bronze = spark.read.parquet(str(BRONZE_DIR))
    silver = limpiar(bronze)

    silver.write.mode("overwrite").partitionBy("fecha").parquet(str(SILVER_DIR))
    print(f"Silver: {silver.count()} filas en {SILVER_DIR}")
