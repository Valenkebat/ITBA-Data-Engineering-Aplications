"""Precios de activos desde la API de FRED (Federal Reserve Bank of St. Louis).

Endpoints:
- GET /fred/series               metadatos de una serie (título, unidad, frecuencia)
- GET /fred/series/observations  valores con filtro observation_start/observation_end
Requiere una API key gratuita.
"""

from __future__ import annotations

from datetime import date
from typing import Any

import requests

from radar_financiero.utils import crear_sesion_http, registrar_ejecucion

BASE_URL = "https://api.stlouisfed.org/fred"


class ErrorFred(RuntimeError):
    """Error de la API de FRED, con la API key oculta."""


def _get(sesion: requests.Session, recurso: str, params: dict[str, str], api_key: str) -> dict[str, Any]:
    """Hace el GET y, si falla, levanta un error que no expone la API key.

    El mensaje de `raise_for_status` incluye la URL completa con la key, y ese
    mensaje terminaría en los logs de Airflow.
    """
    respuesta = sesion.get(
        f"{BASE_URL}/{recurso}",
        params={**params, "api_key": api_key, "file_type": "json"},
        timeout=60,
    )
    if not respuesta.ok:
        raise ErrorFred(f"FRED respondió {respuesta.status_code} en /{recurso} con {params}")
    datos: dict[str, Any] = respuesta.json()
    return datos


@registrar_ejecucion
def extraer_metadatos(
    series_ids: list[str],
    api_key: str,
    sesion: requests.Session | None = None,
) -> list[dict[str, Any]]:
    """Devuelve título, unidad y frecuencia de cada serie."""
    sesion = sesion or crear_sesion_http()
    return [_get(sesion, "series", {"series_id": sid}, api_key)["seriess"][0] for sid in series_ids]


@registrar_ejecucion
def extraer_observaciones(
    series_ids: list[str],
    desde: date,
    hasta: date,
    api_key: str,
    sesion: requests.Session | None = None,
) -> list[dict[str, Any]]:
    """Devuelve las observaciones de cada serie entre `desde` y `hasta`."""
    sesion = sesion or crear_sesion_http()
    registros: list[dict[str, Any]] = []
    for sid in series_ids:
        params = {
            "series_id": sid,
            "observation_start": desde.isoformat(),
            "observation_end": hasta.isoformat(),
        }
        for observacion in _get(sesion, "series/observations", params, api_key)["observations"]:
            registros.append({"series_id": sid, **observacion})
    return registros
