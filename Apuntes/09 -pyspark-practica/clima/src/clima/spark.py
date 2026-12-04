"""Creación de la SparkSession que usan todas las capas."""

from pyspark.sql import SparkSession


def get_spark(app_name: str) -> SparkSession:
    """Crea una SparkSession local (o devuelve la que ya existe).

    - local[*]: corre en esta máquina, con un slot por cada core.
    - files.maxPartitionBytes = 128MB: tamaño máximo de cada partición al
      LEER archivos. Un archivo más grande se parte en varias particiones.
      128MB es el valor por defecto.
    - showConsoleProgress = false: no muestra las barras de progreso
      [Stage 0:> ...] en la consola.
    """
    return (
        SparkSession.builder.appName(app_name)
        .master("local[*]")
        .config("spark.sql.files.maxPartitionBytes", "128MB")
        .config("spark.ui.showConsoleProgress", "false")
        .getOrCreate()
    )
