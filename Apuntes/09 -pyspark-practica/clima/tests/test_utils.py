"""Tests de la consulta y el guardado de los datos crudos (sin Spark)."""

import csv
from pathlib import Path

from clima.constants import API_RESPONSE_EXAMPLE
from clima.utils import build_params, process_data, save_csv

CIUDADES = {"Buenos Aires": (-34.61, -58.38), "Córdoba": (-31.42, -64.18)}


def test_build_params_une_las_coordenadas() -> None:
    params = build_params(CIUDADES)
    assert params["latitude"] == "-34.61,-31.42"
    assert params["longitude"] == "-58.38,-64.18"
    assert "temperature_2m" in params["hourly"]


def test_process_data_devuelve_una_lectura_por_ciudad_y_hora() -> None:
    lecturas = process_data(API_RESPONSE_EXAMPLE, CIUDADES)
    assert len(lecturas) == 4
    assert lecturas[0]["ciudad"] == "Buenos Aires"
    assert lecturas[0]["temperatura_c"] == 22.4
    assert lecturas[3]["ciudad"] == "Córdoba"
    assert lecturas[3]["temperatura_c"] is None


def test_process_data_sin_horas_devuelve_lista_vacia() -> None:
    respuesta = [{"latitude": 0, "longitude": 0, "hourly": None}]
    assert process_data(respuesta, {"X": (0, 0)}) == []


def test_save_csv_escribe_un_archivo_con_las_lecturas(tmp_path: Path) -> None:
    lecturas = process_data(API_RESPONSE_EXAMPLE, CIUDADES)

    path = save_csv(lecturas, carpeta=tmp_path)

    with path.open(encoding="utf-8") as f:
        filas = list(csv.DictReader(f))
    assert path.name.startswith("clima_")
    assert len(filas) == 4
    assert filas[0]["ciudad"] == "Buenos Aires"
    assert filas[0]["consultado"]  # cada fila sabe cuándo se consultó la API
