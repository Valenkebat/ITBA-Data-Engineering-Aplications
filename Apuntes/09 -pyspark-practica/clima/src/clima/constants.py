"""Constantes del proyecto: API de clima, ciudades y carpetas de cada capa."""

import os
from pathlib import Path

# Open-Meteo: API de clima gratuita, sin registro ni API key.
OPEN_METEO_URL = "https://api.open-meteo.com/v1/forecast"

# Ciudades a consultar: nombre -> (latitud, longitud).
CIUDADES: dict[str, tuple[float, float]] = {
    "Buenos Aires": (-34.61, -58.38),
    "Córdoba": (-31.42, -64.18),
    "Rosario": (-32.95, -60.65),
    "Mendoza": (-32.89, -68.84),
    "Salta": (-24.79, -65.41),
    "Bariloche": (-41.13, -71.31),
    "Ushuaia": (-54.80, -68.30),
}

# Variables horarias que pedimos a la API -> nombre de la columna en el CSV.
VARIABLES_HORARIAS: dict[str, str] = {
    "temperature_2m": "temperatura_c",
    "relative_humidity_2m": "humedad_pct",
    "precipitation": "precipitacion_mm",
    "wind_speed_10m": "viento_kmh",
}

# Las horas que devuelve la API están en esta zona horaria.
ZONA_HORARIA = "America/Argentina/Buenos_Aires"

# Días hacia atrás y hacia adelante que trae cada consulta.
PAST_DAYS = 2
FORECAST_DAYS = 1

TRIES = 3
INITIAL_WAIT = 1

# Carpetas de cada capa. DATA_DIR permite cambiar la raíz (por ejemplo, en tests).
DATA_DIR = Path(os.environ.get("DATA_DIR", "data"))
RAW_DIR = DATA_DIR / "raw"
BRONZE_DIR = DATA_DIR / "bronze" / "clima_horario"
SILVER_DIR = DATA_DIR / "silver" / "clima_horario"
GOLD_DIR = DATA_DIR / "gold"

# Respuesta de ejemplo de la API para dos ciudades (recortada a 2 horas).
API_RESPONSE_EXAMPLE = [
    {
        "latitude": -34.625,
        "longitude": -58.375,
        "timezone": ZONA_HORARIA,
        "hourly": {
            "time": ["2026-11-25T00:00", "2026-11-25T01:00"],
            "temperature_2m": [22.4, 21.9],
            "relative_humidity_2m": [68, 71],
            "precipitation": [0.0, 0.2],
            "wind_speed_10m": [11.5, 9.8],
        },
    },
    {
        "latitude": -31.375,
        "longitude": -64.125,
        "timezone": ZONA_HORARIA,
        "hourly": {
            "time": ["2026-11-25T00:00", "2026-11-25T01:00"],
            "temperature_2m": [24.1, None],
            "relative_humidity_2m": [55, 57],
            "precipitation": [0.0, 0.0],
            "wind_speed_10m": [7.2, 6.5],
        },
    },
]
