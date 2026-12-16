"""Test de punta a punta del ELT contra una base PostgreSQL de prueba.

Corre los mismos pasos que el DAG, en el mismo orden: extracción y carga con
Python (con las APIs reemplazadas por datos de ejemplo) y después `dbt build`.
Verifica el modelo, los marts, la idempotencia y la SCD2.

Requiere PostgreSQL y dbt con el adaptador de Postgres. En CI los levanta GitHub
Actions; en local: make e2e
"""

from __future__ import annotations

import os
import shutil
import subprocess
from collections.abc import Iterator
from datetime import date, timedelta
from pathlib import Path
from typing import Any

import pytest

from radar_financiero import pipeline
from radar_financiero.config import ConexionDB
from radar_financiero.extract import argentinadatos, bcra, fred
from radar_financiero.warehouse import conectar, consultar_fila, ejecutar_sql

pytestmark = pytest.mark.e2e

# Empieza con un número, como el schema real (2026_valentin_kebat_schema): obliga a usar comillas.
SCHEMA = "2026_e2e_radar"
S = f'"{SCHEMA}"'  # el schema listo para usar en SQL
DIRECTORIO_DBT = Path(__file__).resolve().parents[2] / "dbt"
# Lunes 8 (feriado) a domingo 14 de diciembre de 2025.
VENTANA = pipeline.Ventana(desde=date(2025, 12, 8), hasta=date(2025, 12, 14))

CATALOGO: dict[str, Any] = {
    "casas": [
        {"casa": "oficial", "nombre": "Dólar oficial", "descripcion": None, "cotiza_todos_los_dias": False},
        {"casa": "blue", "nombre": "Dólar blue", "descripcion": None, "cotiza_todos_los_dias": False},
        {"casa": "contadoconliqui", "nombre": "Contado con liqui", "descripcion": None, "cotiza_todos_los_dias": False},
        {"casa": "cripto", "nombre": "Dólar cripto", "descripcion": None, "cotiza_todos_los_dias": True},
    ],
    "indicadores": [
        {"indicador_id": "bcra_1", "fuente": "bcra", "codigo": "1", "nombre_corto": "Reservas"},
        {"indicador_id": "fred_DCOILWTICO", "fuente": "fred", "codigo": "DCOILWTICO", "nombre_corto": "WTI"},
        {"indicador_id": "fred_SP500", "fuente": "fred", "codigo": "SP500", "nombre_corto": "S&P 500"},
    ],
    "cargado_en": "2025-12-15T09:00:00",
}


@pytest.fixture
def db() -> Iterator[ConexionDB]:
    """Base de prueba con un schema limpio."""
    if not os.getenv("E2E_DB_HOST"):
        pytest.skip("Definí E2E_DB_HOST para correr los tests de punta a punta")
    cfg = ConexionDB(
        host=os.environ["E2E_DB_HOST"],
        port=int(os.getenv("E2E_DB_PORT", "5432")),
        dbname=os.getenv("E2E_DB_NAME", "postgres"),
        user=os.getenv("E2E_DB_USER", "postgres"),
        password=os.getenv("E2E_DB_PASSWORD", "postgres"),
    )
    with conectar(cfg) as conn:
        ejecutar_sql(conn, f"DROP SCHEMA IF EXISTS {S} CASCADE; CREATE SCHEMA {S}")
    yield cfg
    with conectar(cfg) as conn:
        ejecutar_sql(conn, f"DROP SCHEMA IF EXISTS {S} CASCADE")


@pytest.fixture
def apis_falsas(monkeypatch: pytest.MonkeyPatch) -> dict[str, str]:
    """Reemplaza las llamadas a las APIs por datos de ejemplo. Devuelve la unidad del WTI, modificable."""
    unidad_wti = {"valor": "Dollars per Barrel"}

    def cotizaciones(casas: list[str], fechas: list[date]) -> list[dict[str, Any]]:
        # Como la API real: responde todos los días, también fines de semana y feriados.
        base = {"oficial": 1450.0, "blue": 1480.0, "contadoconliqui": 1500.0, "cripto": 1510.0}
        return [
            {"casa": casa, "compra": base[casa] - 20 + f.day, "venta": base[casa] + f.day, "fecha": f.isoformat()}
            for f in fechas
            for casa in casas
        ]

    def feriados(anios: list[int]) -> list[dict[str, Any]]:
        return [{"fecha": "2025-12-08", "tipo": "inamovible", "nombre": "Inmaculada Concepción de María"}]

    def series_bcra(ids: list[str], desde: date, hasta: date) -> list[dict[str, Any]]:
        dias = [desde + timedelta(days=i) for i in range((hasta - desde).days + 1)]
        return [{"idVariable": "1", "fecha": d.isoformat(), "valor": 42000.0 + i} for i, d in enumerate(dias)]

    def observaciones(ids: list[str], desde: date, hasta: date, api_key: str) -> list[dict[str, Any]]:
        dias = [desde + timedelta(days=i) for i in range((hasta - desde).days + 1)]
        filas = []
        for i, d in enumerate(dias):
            # El WTI no tiene dato el tercer día: FRED lo informa con "."
            filas.append({"series_id": "DCOILWTICO", "date": d.isoformat(), "value": "." if i == 2 else "58.5"})
            filas.append({"series_id": "SP500", "date": d.isoformat(), "value": "6800.1"})
        return filas

    def catalogo_bcra() -> list[dict[str, Any]]:
        return [{"idVariable": 1, "descripcion": "Reservas", "unidadExpresion": "Millones de USD", "periodicidad": "D"}]

    def metadatos_fred(ids: list[str], api_key: str) -> list[dict[str, Any]]:
        return [
            {"id": "DCOILWTICO", "title": "WTI", "units": unidad_wti["valor"], "frequency": "Daily"},
            {"id": "SP500", "title": "S&P 500", "units": "Index", "frequency": "Daily, Close"},
        ]

    monkeypatch.setattr(argentinadatos, "extraer_cotizaciones", cotizaciones)
    monkeypatch.setattr(argentinadatos, "extraer_feriados", feriados)
    monkeypatch.setattr(bcra, "extraer_series", series_bcra)
    monkeypatch.setattr(bcra, "extraer_catalogo", catalogo_bcra)
    monkeypatch.setattr(fred, "extraer_observaciones", observaciones)
    monkeypatch.setattr(fred, "extraer_metadatos", metadatos_fred)
    return unidad_wti


def _extraer_y_cargar(cfg: ConexionDB, ventana: pipeline.Ventana, catalogo: dict[str, Any], base: Path) -> None:
    """Extracción y carga (EL): los mismos pasos que las tareas de Python del DAG."""
    rutas = {
        "raw_argentinadatos_cotizaciones": pipeline.paso_extraer_dolar(ventana, catalogo, base),
        "raw_argentinadatos_feriados": pipeline.paso_extraer_feriados(ventana, base),
        "raw_bcra_valores": pipeline.paso_extraer_bcra(ventana, catalogo, base),
        "raw_fred_observaciones": pipeline.paso_extraer_fred(ventana, catalogo, base, api_key="falsa"),
        "raw_bcra_catalogo": pipeline.paso_extraer_catalogo_bcra(catalogo, base),
        "raw_fred_series": pipeline.paso_extraer_series_fred(catalogo, base, api_key="falsa"),
    }
    pipeline.paso_cargar_raw(ventana, catalogo, rutas, cfg=cfg, schema=SCHEMA)


def _dbt_build(cfg: ConexionDB, tmp_path: Path) -> None:
    """Transformación (T): el mismo `dbt build` que la tarea dbt_build del DAG, contra PostgreSQL."""
    dbt = os.getenv("DBT_BIN") or shutil.which("dbt")
    if not dbt:
        pytest.fail("No se encontró dbt: instalá requirements-dbt.txt o definí DBT_BIN")
    entorno = {
        **os.environ,
        "DBT_TARGET": "postgres",
        "REDSHIFT_HOST": cfg.host,
        "REDSHIFT_PORT": str(cfg.port),
        "REDSHIFT_DB": cfg.dbname,
        "REDSHIFT_USER": cfg.user,
        "REDSHIFT_PASSWORD": cfg.password,
        "REDSHIFT_SCHEMA": SCHEMA,
    }
    comando = [
        dbt, "build",
        "--project-dir", str(DIRECTORIO_DBT), "--profiles-dir", str(DIRECTORIO_DBT),
        "--target-path", str(tmp_path / "dbt_target"), "--log-path", str(tmp_path / "dbt_logs"),
    ]  # fmt: skip
    resultado = subprocess.run(comando, env=entorno, capture_output=True, text=True, check=False)
    assert resultado.returncode == 0, resultado.stdout[-4000:]


def _correr(cfg: ConexionDB, ventana: pipeline.Ventana, catalogo: dict[str, Any], tmp_path: Path) -> None:
    _extraer_y_cargar(cfg, ventana, catalogo, tmp_path / "staging")
    _dbt_build(cfg, tmp_path)


def _contar(cfg: ConexionDB, tabla: str, condicion: str = "1 = 1") -> int:
    with conectar(cfg) as conn:
        return int(consultar_fila(conn, f"SELECT COUNT(*) FROM {S}.{tabla} WHERE {condicion}")[0])


def test_elt_carga_crudo_y_dbt_construye_el_modelo(db: ConexionDB, apis_falsas: dict[str, str], tmp_path: Path) -> None:
    _correr(db, VENTANA, CATALOGO, tmp_path)

    # Raw: todo lo que respondió la API, fines de semana y feriado incluidos.
    assert _contar(db, "raw_argentinadatos_cotizaciones") == 4 * 7
    assert _contar(db, "raw_fred_observaciones", "observation_value = '.'") == 1
    # dbt: 3 casas en los 4 días con mercado (9 al 12; el 8 es feriado) + cripto los 7 días.
    assert _contar(db, "fact_cotizacion_dolar") == 3 * 4 + 7
    assert _contar(db, "fact_cotizacion_dolar", "casa = 'blue' AND fecha IN ('2025-12-08', '2025-12-13')") == 0
    assert _contar(db, "fact_indicador_diario") == 7 + 6 + 7  # reservas + WTI (sin el ".") + S&P 500
    assert _contar(db, "dim_indicador") == 3
    assert _contar(db, "dim_fecha", "es_feriado") == 1
    assert _contar(db, "mart_brecha_diaria") == 7
    # Solo el WTI está en dólares (el S&P 500 es un índice): 6 días con dato.
    # Sin mercado cambiario, toma el último día hábil (13 y 14 → 12); el 8 no tiene uno previo cargado.
    assert _contar(db, "mart_activos_en_pesos") == 6
    assert _contar(db, "mart_activos_en_pesos", "oficial_venta IS NOT NULL") == 5
    assert _contar(db, "mart_activos_en_pesos", "fecha = '2025-12-14' AND fecha_dolar = '2025-12-12'") == 1

    with conectar(db) as conn:
        brecha = consultar_fila(conn, f"SELECT brecha_blue_pct FROM {S}.mart_brecha_diaria WHERE fecha = '2025-12-09'")[
            0
        ]
    assert brecha == pytest.approx((1489 / 1459 - 1) * 100)


def test_correr_dos_veces_no_duplica(db: ConexionDB, apis_falsas: dict[str, str], tmp_path: Path) -> None:
    _correr(db, VENTANA, CATALOGO, tmp_path)
    _correr(db, VENTANA, CATALOGO, tmp_path)

    assert _contar(db, "raw_argentinadatos_cotizaciones") == 28
    assert _contar(db, "fact_cotizacion_dolar") == 19
    assert _contar(db, "fact_indicador_diario") == 20
    assert _contar(db, "dim_indicador") == 3


def test_scd2_guarda_el_historial_cuando_cambia_un_atributo(
    db: ConexionDB, apis_falsas: dict[str, str], tmp_path: Path
) -> None:
    _correr(db, VENTANA, CATALOGO, tmp_path)
    activos_antes = _contar(db, "mart_activos_en_pesos")

    # Días después, FRED cambia la unidad del WTI.
    apis_falsas["valor"] = "U.S. Dollars per Barrel"
    _correr(db, pipeline.Ventana(desde=date(2025, 12, 15), hasta=date(2025, 12, 16)), CATALOGO, tmp_path)

    wti = "indicador_id = 'fred_DCOILWTICO'"
    assert _contar(db, "snap_indicadores", wti) == 2
    assert _contar(db, "dim_indicador", wti) == 2
    assert _contar(db, "dim_indicador", f"{wti} AND es_actual AND unidad = 'U.S. Dollars per Barrel'") == 1
    assert _contar(db, "dim_indicador", f"{wti} AND valido_desde = '1900-01-01'") == 1

    with conectar(db) as conn:
        # Los valores de 2025 conservan la versión vigente en su fecha ("as-was")...
        unidad_hecho = consultar_fila(
            conn,
            f"""
            SELECT d.unidad
            FROM {S}.fact_indicador_diario f
            JOIN {S}.dim_indicador d ON d.indicador_sk = f.indicador_sk
            WHERE f.indicador_id = 'fred_DCOILWTICO' AND f.fecha = '2025-12-12'
            """,
        )[0]
        # ...y el mart describe cada serie con su versión actual ("as-is").
        unidad_mart = consultar_fila(
            conn, f"SELECT MAX(unidad) FROM {S}.mart_activos_en_pesos WHERE indicador_id = 'fred_DCOILWTICO'"
        )[0]
    assert unidad_hecho == "Dollars per Barrel"
    assert unidad_mart == "U.S. Dollars per Barrel"
    assert _contar(db, "mart_activos_en_pesos") >= activos_antes


def test_un_test_de_calidad_que_falla_frena_dbt(db: ConexionDB, apis_falsas: dict[str, str], tmp_path: Path) -> None:
    _extraer_y_cargar(db, VENTANA, CATALOGO, tmp_path / "staging")
    with conectar(db) as conn:  # una cotización con venta muy por debajo de la compra
        ejecutar_sql(
            conn,
            f"UPDATE {S}.raw_argentinadatos_cotizaciones SET venta = '100' "
            "WHERE casa = 'blue' AND fecha = '2025-12-09'",
        )

    with pytest.raises(AssertionError, match="entre"):
        _dbt_build(db, tmp_path)
