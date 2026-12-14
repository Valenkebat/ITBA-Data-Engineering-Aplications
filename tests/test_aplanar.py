"""Tests del aplanado a la capa raw."""

from __future__ import annotations

from radar_financiero.aplanar import COLUMNAS_RAW, aplanar
from tests.conftest import cargar_json


def test_cotizaciones_quedan_como_texto_y_sin_transformar() -> None:
    df = aplanar("raw_argentinadatos_cotizaciones", [cargar_json("argentinadatos_blue_2025-12-10.json")])

    assert list(df.columns) == COLUMNAS_RAW["raw_argentinadatos_cotizaciones"]
    assert df.iloc[0].to_dict() == {"casa": "blue", "compra": "1420.0", "venta": "1440.0", "fecha": "2025-12-10"}


def test_bcra_usa_los_nombres_de_la_api_en_minuscula() -> None:
    catalogo = cargar_json("bcra_catalogo.json")["results"]

    df = aplanar("raw_bcra_catalogo", catalogo)

    assert df.iloc[0]["idvariable"] == "1"
    assert df.iloc[0]["unidadexpresion"] == "En millones de USD"


def test_fred_conserva_el_punto_y_renombra_date_y_value() -> None:
    observaciones = cargar_json("fred_observaciones_DCOILWTICO.json")["observations"]
    registros = [{"series_id": "DCOILWTICO", **o} for o in observaciones]

    df = aplanar("raw_fred_observaciones", registros)

    # En ELT, el "." llega crudo a raw; lo descarta dbt en staging.
    assert df["observation_value"].tolist() == ["58.25", ".", "57.90"]
    assert df["observation_date"].tolist()[0] == "2025-12-10"


def test_campos_faltantes_quedan_nulos_y_los_sobrantes_se_ignoran() -> None:
    df = aplanar("raw_argentinadatos_cotizaciones", [{"casa": "blue", "fecha": "2025-12-10", "extra": 1}])

    assert df.iloc[0]["compra"] is None
    assert "extra" not in df.columns


def test_booleanos_de_la_configuracion_viajan_como_texto() -> None:
    casas = [{"casa": "cripto", "nombre": "Dólar cripto", "descripcion": None, "cotiza_todos_los_dias": True}]

    df = aplanar("raw_config_casas", casas)

    assert df.iloc[0]["cotiza_todos_los_dias"] == "True"
    assert df.iloc[0]["descripcion"] is None


def test_sin_registros_devuelve_tabla_vacia_con_columnas() -> None:
    df = aplanar("raw_bcra_valores", [])

    assert df.empty
    assert list(df.columns) == COLUMNAS_RAW["raw_bcra_valores"]
