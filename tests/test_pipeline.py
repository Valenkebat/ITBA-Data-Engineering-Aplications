"""Tests de la ventana de cada corrida y de qué reemplaza la carga."""

from __future__ import annotations

from datetime import UTC, date, datetime

import pytest

from radar_financiero.pipeline import Ventana, _reglas_de_reemplazo, calcular_ventana


def test_ventana_toma_el_dia_completo_del_intervalo() -> None:
    ventana = calcular_ventana(datetime(2025, 12, 13, 9, tzinfo=UTC), datetime(2025, 12, 14, 9, tzinfo=UTC))

    assert ventana.desde == ventana.hasta == date(2025, 12, 13)


def test_ventana_con_reproceso_extiende_hacia_atras() -> None:
    ventana = calcular_ventana(datetime(2025, 12, 13, tzinfo=UTC), datetime(2025, 12, 14, tzinfo=UTC), 7)

    assert ventana.desde == date(2025, 12, 6)
    assert ventana.hasta == date(2025, 12, 13)
    assert len(ventana.fechas) == 8


def test_ventana_rechaza_intervalos_de_menos_de_un_dia() -> None:
    with pytest.raises(ValueError):
        calcular_ventana(datetime(2025, 12, 13, 9, tzinfo=UTC), datetime(2025, 12, 13, 10, tzinfo=UTC))


def test_ventana_que_cruza_el_anio_pide_feriados_de_los_dos() -> None:
    assert Ventana(desde=date(2025, 12, 28), hasta=date(2026, 1, 3)).anios == [2025, 2026]


def test_carga_reemplaza_solo_la_ventana_y_las_casas_e_indicadores_del_catalogo() -> None:
    catalogo = {
        "casas": [{"casa": "oficial"}, {"casa": "blue"}],
        "indicadores": [{"indicador_id": "bcra_1", "fuente": "bcra", "codigo": "1"}],
    }

    reglas = _reglas_de_reemplazo(Ventana(desde=date(2025, 12, 8), hasta=date(2025, 12, 14)), catalogo)

    condicion, params = reglas["raw_argentinadatos_cotizaciones"]
    assert "fecha BETWEEN" in condicion
    assert params == {"desde": "2025-12-08", "hasta": "2025-12-14", "casas": ("oficial", "blue")}
    assert reglas["raw_bcra_valores"][1]["ids"] == ("1",)
    assert "raw_fred_observaciones" not in reglas  # sin series de FRED configuradas, no se toca
    assert reglas["raw_bcra_catalogo"] == ("1 = 1", {})  # el catálogo se reemplaza completo
