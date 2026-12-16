"""Test de estructura del DAG. Se saltea si Airflow no está instalado (por ejemplo, en CI)."""

from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

pytest.importorskip("airflow")

from airflow.timetables.interval import CronDataIntervalTimetable  # noqa: E402

RUTA_DAG = Path(__file__).resolve().parents[1] / "dags" / "radar_financiero_dag.py"
EXTRACCIONES = {
    "extraer_dolar",
    "extraer_feriados",
    "extraer_bcra",
    "extraer_fred",
    "extraer_catalogo_bcra",
    "extraer_series_fred",
}


def _cargar_dag():  # type: ignore[no-untyped-def]
    spec = importlib.util.spec_from_file_location("radar_financiero_dag", RUTA_DAG)
    assert spec and spec.loader
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo.dag_radar_financiero


def test_dag_tiene_las_tareas_y_el_orden_esperados() -> None:
    dag = _cargar_dag()

    assert set(dag.task_ids) == {"leer_configuracion", *EXTRACCIONES, "cargar_raw", "dbt_build"}
    assert dag.get_task("cargar_raw").upstream_task_ids == {"leer_configuracion", *EXTRACCIONES}
    assert dag.get_task("dbt_build").upstream_task_ids == {"cargar_raw"}


def test_dag_usa_intervalos_de_datos() -> None:
    dag = _cargar_dag()

    assert isinstance(dag.timetable, CronDataIntervalTimetable)
    assert dag.max_active_runs == 1


def test_tareas_que_escriben_el_warehouse_van_de_a_una() -> None:
    # Un backfill puede tener varias corridas activas: cargar_raw y dbt_build no se pisan.
    dag = _cargar_dag()
    for task_id in ("cargar_raw", "dbt_build"):
        assert dag.get_task(task_id).max_active_tis_per_dag == 1
