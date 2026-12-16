"""DAG diario ELT: dólar, variables del BCRA y precios de activos en FRED.

- Extracción y carga (EL), con Python: cada tarea `extraer_*` pide a una API solo
  la ventana de la corrida y la guarda aplanada en staging (Parquet). `cargar_raw`
  la lleva tal cual a la capa raw de Redshift.
- Transformación (T), con dbt: `dbt_build` construye staging, el modelo estrella
  con la SCD2 y los marts dentro de Redshift, y corre los tests de calidad.

La ventana sale del `data_interval` de cada corrida, más los días de reproceso de
la Airflow Variable `radar_dias_reproceso`. Todo es idempotente: repetir una
corrida reemplaza su ventana en la capa raw y dbt reconstruye el modelo.
"""

from __future__ import annotations

from datetime import timedelta
from typing import Any

import pendulum
from airflow.sdk import Variable, dag, get_current_context, task
from airflow.timetables.interval import CronDataIntervalTimetable

from radar_financiero import pipeline

VARIABLE_DIAS_REPROCESO = "radar_dias_reproceso"

# dbt vive en un entorno virtual aparte dentro de la imagen (sus dependencias chocan
# con las de Airflow). target y logs van a /tmp para no escribir en el proyecto montado.
COMANDO_DBT = (
    '"${DBT_BIN:-dbt}" build '
    '--project-dir "$DBT_PROJECT_DIR" --profiles-dir "$DBT_PROJECT_DIR" '
    "--target-path /tmp/dbt/target --log-path /tmp/dbt/logs"
)


def _ventana() -> pipeline.Ventana:
    """Calcula la ventana de la corrida a partir del contexto de Airflow."""
    contexto = get_current_context()
    dias_reproceso = int(Variable.get(VARIABLE_DIAS_REPROCESO, default="7"))
    return pipeline.calcular_ventana(contexto["data_interval_start"], contexto["data_interval_end"], dias_reproceso)


@dag(
    dag_id="radar_financiero",
    # En Airflow 3 un cron suelto genera corridas sin intervalo (inicio == fin).
    # Este timetable mantiene intervalos diarios contiguos: corre a las 09:00 UTC
    # y procesa el día anterior completo.
    schedule=CronDataIntervalTimetable("0 9 * * *", timezone="UTC"),
    # start_date temprano para poder hacer backfill de historia; catchup=False evita
    # que al activar el DAG se creen cientos de corridas pendientes.
    start_date=pendulum.datetime(2024, 1, 1, tz="UTC"),
    catchup=False,
    max_active_runs=1,
    default_args={"retries": 2, "retry_delay": timedelta(minutes=5)},
    tags=["finanzas", "argentina", "elt"],
    doc_md=__doc__,
)
def radar_financiero() -> None:
    """Define las tareas y sus dependencias."""

    @task
    def leer_configuracion() -> dict[str, Any]:
        return pipeline.paso_leer_configuracion()

    @task
    def extraer_dolar(catalogo: dict[str, Any]) -> str:
        return pipeline.paso_extraer_dolar(_ventana(), catalogo)

    @task
    def extraer_feriados() -> str:
        return pipeline.paso_extraer_feriados(_ventana())

    @task
    def extraer_bcra(catalogo: dict[str, Any]) -> str:
        return pipeline.paso_extraer_bcra(_ventana(), catalogo)

    @task
    def extraer_fred(catalogo: dict[str, Any]) -> str:
        return pipeline.paso_extraer_fred(_ventana(), catalogo)

    @task
    def extraer_catalogo_bcra(catalogo: dict[str, Any]) -> str:
        return pipeline.paso_extraer_catalogo_bcra(catalogo)

    @task
    def extraer_series_fred(catalogo: dict[str, Any]) -> str:
        return pipeline.paso_extraer_series_fred(catalogo)

    # Los backfills tienen su propio max_active_runs (por defecto 10), independiente del
    # del DAG. Estas dos tareas escriben el mismo schema: de a una por vez, aunque haya
    # varias corridas activas. Las extracciones sí pueden ir en paralelo.
    @task(max_active_tis_per_dag=1)
    def cargar_raw(catalogo: dict[str, Any], rutas: dict[str, str]) -> None:
        pipeline.paso_cargar_raw(_ventana(), catalogo, rutas)

    @task.bash(max_active_tis_per_dag=1)
    def dbt_build() -> str:
        return COMANDO_DBT

    catalogo = leer_configuracion()
    rutas = {
        "raw_argentinadatos_cotizaciones": extraer_dolar(catalogo),
        "raw_argentinadatos_feriados": extraer_feriados(),
        "raw_bcra_valores": extraer_bcra(catalogo),
        "raw_fred_observaciones": extraer_fred(catalogo),
        "raw_bcra_catalogo": extraer_catalogo_bcra(catalogo),
        "raw_fred_series": extraer_series_fred(catalogo),
    }
    cargar_raw(catalogo, rutas) >> dbt_build()


dag_radar_financiero = radar_financiero()
