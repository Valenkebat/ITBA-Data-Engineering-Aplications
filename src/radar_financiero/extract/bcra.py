"""Variables monetarias desde la API de Estadísticas Monetarias v4.0 del BCRA.

Endpoints:
- GET /estadisticas/v4.0/monetarias               catálogo de variables
- GET /estadisticas/v4.0/monetarias/{idVariable}  serie con filtro desde/hasta
No requiere autenticación.
"""

from __future__ import annotations

from datetime import date
from typing import Any

import requests

from radar_financiero.config import bcra_verificacion_ssl
from radar_financiero.utils import crear_sesion_http, registrar_ejecucion

BASE_URL = "https://api.bcra.gob.ar/estadisticas/v4.0/monetarias"
LIMITE_MAXIMO = 3000


def _sesion(sesion: requests.Session | None) -> requests.Session:
    return sesion or crear_sesion_http(verificar_ssl=bcra_verificacion_ssl())


@registrar_ejecucion
def extraer_catalogo(sesion: requests.Session | None = None) -> list[dict[str, Any]]:
    """Devuelve el catálogo completo de variables con su descripción, unidad y periodicidad.

    El catálogo tiene más variables que el máximo por página (`metadata.resultset.count`
    es el total), así que se pide página por página con `offset` hasta tenerlas todas.
    """
    sesion = _sesion(sesion)
    resultados: list[dict[str, Any]] = []
    while True:
        params = {"limit": str(LIMITE_MAXIMO), "offset": str(len(resultados))}
        respuesta = sesion.get(BASE_URL, params=params, timeout=60)
        respuesta.raise_for_status()
        cuerpo = respuesta.json()
        pagina = cuerpo["results"]
        resultados.extend(pagina)
        total = cuerpo["metadata"]["resultset"]["count"]
        if not pagina or len(resultados) >= total:
            return resultados


@registrar_ejecucion
def extraer_series(
    ids_variables: list[str],
    desde: date,
    hasta: date,
    sesion: requests.Session | None = None,
) -> list[dict[str, Any]]:
    """Devuelve los valores diarios de cada variable entre `desde` y `hasta`.

    La respuesta anida los valores en `results[].detalle[]`; acá se aplanan a un
    registro por variable y fecha.
    """
    sesion = _sesion(sesion)
    registros: list[dict[str, Any]] = []
    params = {"desde": desde.isoformat(), "hasta": hasta.isoformat(), "limit": str(LIMITE_MAXIMO)}
    for id_variable in ids_variables:
        respuesta = sesion.get(f"{BASE_URL}/{id_variable}", params=params, timeout=60)
        respuesta.raise_for_status()
        for resultado in respuesta.json()["results"]:
            for punto in resultado.get("detalle", []):
                registros.append({"idVariable": str(id_variable), **punto})
    return registros
