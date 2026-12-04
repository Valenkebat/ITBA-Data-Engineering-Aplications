"""Consulta a la API de Open-Meteo y guardado de los datos crudos en CSV.

Este paso no usa Spark: es una consulta HTTP chica. Spark entra a partir
de bronze, cuando hay que procesar todos los CSV acumulados.
"""

import csv
import time
from datetime import UTC, datetime, timedelta, timezone
from pathlib import Path
from typing import Any, TypedDict

import requests

from clima.constants import (
    CIUDADES,
    FORECAST_DAYS,
    INITIAL_WAIT,
    PAST_DAYS,
    TRIES,
    VARIABLES_HORARIAS,
    ZONA_HORARIA,
)


class OpenMeteoError(Exception):
    """La API de Open-Meteo no respondió después de los reintentos."""


class Lectura(TypedDict):
    """Una lectura horaria del clima en una ciudad.

    Attributes
    ----------
    ciudad : str
        Nombre de la ciudad.
    latitud, longitud : float
        Coordenadas del punto de la grilla que devolvió la API.
    hora : str
        Hora local en formato ISO, por ejemplo "2026-11-25T14:00".
    temperatura_c : float or None
        Temperatura a 2 metros, en grados Celsius.
    humedad_pct : float or None
        Humedad relativa, en porcentaje.
    precipitacion_mm : float or None
        Lluvia en esa hora, en milímetros.
    viento_kmh : float or None
        Velocidad del viento a 10 metros, en km/h.
    consultado : str
        Cuándo se consultó la API, en hora argentina. Por ejemplo
        "2026-11-25T12:33:21".
    """

    ciudad: str
    latitud: float
    longitud: float
    hora: str
    temperatura_c: float | None
    humedad_pct: float | None
    precipitacion_mm: float | None
    viento_kmh: float | None
    consultado: str


def build_params(ciudades: dict[str, tuple[float, float]]) -> dict[str, Any]:
    """Arma los parámetros de la consulta para varias ciudades a la vez.

    Open-Meteo acepta varias coordenadas separadas por coma y devuelve
    una respuesta por ciudad, en el mismo orden.
    """
    return {
        "latitude": ",".join(str(lat) for lat, _ in ciudades.values()),
        "longitude": ",".join(str(lon) for _, lon in ciudades.values()),
        "hourly": ",".join(VARIABLES_HORARIAS),
        "timezone": ZONA_HORARIA,
        "past_days": PAST_DAYS,
        "forecast_days": FORECAST_DAYS,
    }


def get_api(
    url: str, ciudades: dict[str, tuple[float, float]] = CIUDADES
) -> list[dict[str, Any]]:
    """Consulta el clima horario de las ciudades, con reintentos.

    Args:
        url: URL del endpoint forecast de Open-Meteo.
        ciudades: Ciudades a consultar: nombre -> (latitud, longitud).

    Returns:
        Una respuesta por ciudad, en el mismo orden que `ciudades`.

    Raises:
        OpenMeteoError: Si la API no respondió después de TRIES intentos.
    """
    print(f"Consultando Open-Meteo para {len(ciudades)} ciudades")
    params = build_params(ciudades)
    for intento in range(1, TRIES + 1):
        try:
            r = requests.get(url, params=params, timeout=10)
            r.raise_for_status()
            break  # salió bien: salimos del for
        except requests.RequestException as e:
            if intento == TRIES:
                raise OpenMeteoError(
                    f"No se pudo consultar Open-Meteo después de {TRIES} intentos: {e}"
                ) from e
            espera = INITIAL_WAIT * 2 ** (intento - 1)
            print(f"Intento {intento} falló ({e}). Reintento en {espera} s...")
            time.sleep(espera)

    data = r.json()
    # Con una sola ciudad la API devuelve un objeto; con varias, una lista.
    return data if isinstance(data, list) else [data]


def process_data(
    data: list[dict[str, Any]], ciudades: dict[str, tuple[float, float]] = CIUDADES
) -> list[Lectura]:
    """Convierte la respuesta de la API en una lectura por ciudad y hora.

    Args:
        data: Respuestas de la API, una por ciudad, en el orden de `ciudades`.
        ciudades: Las mismas ciudades que se usaron en la consulta.

    Returns:
        Una lectura por ciudad y hora. Lista vacía si la API no devolvió horas.
    """
    # Hora de la consulta en hora argentina (UTC-3, sin horario de verano):
    # la misma zona que las horas de la API, para poder compararlas.
    argentina = timezone(timedelta(hours=-3))
    consultado = datetime.now(argentina).strftime("%Y-%m-%dT%H:%M:%S")
    lecturas: list[Lectura] = []
    for ciudad, respuesta in zip(ciudades, data, strict=True):
        horario = respuesta.get("hourly") or {}
        horas = horario.get("time") or []
        for i, hora in enumerate(horas):
            lecturas.append(
                {
                    "ciudad": ciudad,
                    "latitud": respuesta["latitude"],
                    "longitud": respuesta["longitude"],
                    "hora": hora,
                    "temperatura_c": horario["temperature_2m"][i],
                    "humedad_pct": horario["relative_humidity_2m"][i],
                    "precipitacion_mm": horario["precipitation"][i],
                    "viento_kmh": horario["wind_speed_10m"][i],
                    "consultado": consultado,
                }
            )
    return lecturas


def save_csv(lecturas: list[Lectura], carpeta: str | Path = "data/raw") -> Path:
    """Guarda las lecturas en un CSV nuevo, con la fecha y hora en el nombre.

    Parameters
    ----------
    lecturas : list[Lectura]
        Lecturas a guardar.
    carpeta : str or Path, optional
        Carpeta de destino; se crea si no existe. Por defecto "data/raw".

    Returns
    -------
    Path
        La ruta del archivo escrito.
    """
    destino = Path(carpeta)
    destino.mkdir(parents=True, exist_ok=True)
    ts = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    path = destino / f"clima_{ts}.csv"

    columnas = list(Lectura.__annotations__)
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=columnas)
        writer.writeheader()
        writer.writerows(lecturas)

    return path
