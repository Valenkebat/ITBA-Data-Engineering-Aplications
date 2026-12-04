"""clima: clima horario de ciudades argentinas, procesado con PySpark."""

from clima.constants import OPEN_METEO_URL, RAW_DIR
from clima.utils import get_api, process_data, save_csv


def main() -> None:
    """Consulta la API y guarda las lecturas crudas en un CSV nuevo."""
    data = get_api(OPEN_METEO_URL)
    lecturas = process_data(data)
    path = save_csv(lecturas, carpeta=RAW_DIR)
    print(f"Guardadas {len(lecturas)} lecturas en {path}")
