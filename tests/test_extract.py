"""Tests de los extractores con una sesión HTTP falsa (sin red)."""

from __future__ import annotations

from datetime import date

import pytest

from radar_financiero.extract import argentinadatos, bcra, fred
from tests.conftest import RespuestaFalsa, cargar_json


def test_argentinadatos_arma_la_url_con_fecha_en_formato_de_la_api() -> None:
    assert argentinadatos.url_cotizacion("blue", date(2025, 12, 1)).endswith("/dolares/blue/2025/12/01")


def test_argentinadatos_saltea_dias_sin_cotizacion(sesion_falsa, monkeypatch) -> None:
    monkeypatch.setattr(argentinadatos, "PAUSA_ENTRE_LLAMADAS_S", 0)
    url = argentinadatos.url_cotizacion("blue", date(2025, 12, 10))
    sesion = sesion_falsa({url: RespuestaFalsa(200, cargar_json("argentinadatos_blue_2025-12-10.json"))})

    registros = argentinadatos.extraer_cotizaciones(["blue"], [date(2025, 12, 10), date(2025, 12, 13)], sesion=sesion)

    assert len(sesion.pedidos) == 2  # pidió los dos días
    assert registros == [{"casa": "blue", "compra": 1420.0, "venta": 1440.0, "fecha": "2025-12-10"}]


def test_bcra_aplana_el_detalle_y_pasa_las_fechas(sesion_falsa) -> None:
    sesion = sesion_falsa({f"{bcra.BASE_URL}/1": RespuestaFalsa(200, cargar_json("bcra_serie_1.json"))})

    registros = bcra.extraer_series(["1"], date(2025, 12, 10), date(2025, 12, 11), sesion=sesion)

    assert len(registros) == 2
    assert registros[0] == {"idVariable": "1", "fecha": "2025-12-11", "valor": 42010.0}
    assert sesion.pedidos[0][1]["desde"] == "2025-12-10"
    assert sesion.pedidos[0][1]["hasta"] == "2025-12-11"


def test_fred_pide_la_ventana_y_agrega_el_id_de_serie(sesion_falsa) -> None:
    url = f"{fred.BASE_URL}/series/observations"
    sesion = sesion_falsa({url: RespuestaFalsa(200, cargar_json("fred_observaciones_DCOILWTICO.json"))})

    registros = fred.extraer_observaciones(["DCOILWTICO"], date(2025, 12, 8), date(2025, 12, 12), "clave", sesion)

    assert len(registros) == 3
    assert registros[0]["series_id"] == "DCOILWTICO"
    params = sesion.pedidos[0][1]
    assert params["observation_start"] == "2025-12-08"
    assert params["observation_end"] == "2025-12-12"


def test_fred_no_expone_la_api_key_en_los_errores(sesion_falsa) -> None:
    sesion = sesion_falsa({f"{fred.BASE_URL}/series": RespuestaFalsa(400)})

    with pytest.raises(fred.ErrorFred) as error:
        fred.extraer_metadatos(["DCOILWTICO"], "clave-secreta", sesion)

    assert "clave-secreta" not in str(error.value)


def test_argentinadatos_feriados_saltea_anios_no_publicados(sesion_falsa) -> None:
    feriados_2025 = [{"fecha": "2025-12-08", "tipo": "inamovible", "nombre": "Inmaculada Concepción de María"}]
    sesion = sesion_falsa({f"{argentinadatos.URL_FERIADOS}/2025": RespuestaFalsa(200, feriados_2025)})

    assert argentinadatos.extraer_feriados([2025, 2027], sesion=sesion) == feriados_2025


class SesionPaginada:
    """Devuelve el catálogo del BCRA de a `por_pagina` variables, como la API real."""

    def __init__(self, total: int, por_pagina: int) -> None:
        self.total, self.por_pagina = total, por_pagina
        self.offsets: list[int] = []

    def get(self, url: str, params: dict | None = None, timeout: int | None = None) -> RespuestaFalsa:
        offset = int((params or {})["offset"])
        self.offsets.append(offset)
        ids = range(offset + 1, min(offset + self.por_pagina, self.total) + 1)
        cuerpo = {
            "metadata": {"resultset": {"count": self.total, "offset": offset, "limit": self.por_pagina}},
            "results": [{"idVariable": i, "descripcion": f"Variable {i}"} for i in ids],
        }
        return RespuestaFalsa(200, cuerpo)


def test_bcra_catalogo_pide_todas_las_paginas() -> None:
    sesion = SesionPaginada(total=4037, por_pagina=3000)

    catalogo = bcra.extraer_catalogo(sesion=sesion)

    assert len(catalogo) == 4037
    assert sesion.offsets == [0, 3000]
