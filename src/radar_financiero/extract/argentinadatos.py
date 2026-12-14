"""Cotizaciones del dólar y feriados desde la API de ArgentinaDatos.

Endpoints:
- GET /v1/cotizaciones/dolares/{casa}/{YYYY/MM/DD}  cotización de una casa en una fecha
- GET /v1/feriados/{año}                            feriados nacionales del año
No requiere autenticación.
"""

from __future__ import annotations

import time
from datetime import date
from typing import Any

import requests

from radar_financiero.utils import crear_sesion_http, registrar_ejecucion

BASE_URL = "https://api.argentinadatos.com/v1/cotizaciones/dolares"
URL_FERIADOS = "https://api.argentinadatos.com/v1/feriados"
PAUSA_ENTRE_LLAMADAS_S = 0.2


def url_cotizacion(casa: str, fecha: date) -> str:
    """URL de la cotización de una casa en una fecha."""
    return f"{BASE_URL}/{casa}/{fecha:%Y/%m/%d}"


@registrar_ejecucion
def extraer_cotizaciones(
    casas: list[str],
    fechas: list[date],
    sesion: requests.Session | None = None,
) -> list[dict[str, Any]]:
    """Pide la cotización de cada casa para cada fecha indicada.

    La API sirve un archivo por fecha: los fines de semana y feriados responde
    200 con el último valor hábil repetido, y solo responde 404 cuando el archivo
    no existe (por ejemplo, una fecha futura). Por eso quien llama decide qué
    fechas pedir para cada casa, y los 404 se saltean. La respuesta puede ser un
    objeto o una lista; se normaliza a una lista de registros.
    """
    sesion = sesion or crear_sesion_http()
    registros: list[dict[str, Any]] = []
    for fecha in fechas:
        for casa in casas:
            respuesta = sesion.get(url_cotizacion(casa, fecha), timeout=30)
            if respuesta.status_code == 404:
                continue
            respuesta.raise_for_status()
            cuerpo = respuesta.json()
            items = cuerpo if isinstance(cuerpo, list) else [cuerpo]
            for item in items:
                # La casa se completa desde el pedido por si la respuesta no la trae.
                registros.append({"casa": casa, **item})
            time.sleep(PAUSA_ENTRE_LLAMADAS_S)
    return registros


@registrar_ejecucion
def extraer_feriados(anios: list[int], sesion: requests.Session | None = None) -> list[dict[str, Any]]:
    """Devuelve los feriados nacionales de cada año (`fecha`, `tipo`, `nombre`).

    Si un año todavía no está publicado (404), se devuelve sin feriados para ese año.
    """
    sesion = sesion or crear_sesion_http()
    feriados: list[dict[str, Any]] = []
    for anio in anios:
        respuesta = sesion.get(f"{URL_FERIADOS}/{anio}", timeout=30)
        if respuesta.status_code == 404:
            continue
        respuesta.raise_for_status()
        feriados.extend(respuesta.json())
    return feriados
