"""Utilidades compartidas: decorador de logging y sesión HTTP con reintentos."""

from __future__ import annotations

import functools
import logging
import time
from collections.abc import Callable, Sized

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

logger = logging.getLogger(__name__)

USER_AGENT = "radar-financiero-ar/1.0"


def registrar_ejecucion[**P, R](func: Callable[P, R]) -> Callable[P, R]:
    """Decorador que registra inicio, duración, cantidad de resultados y errores.

    Se usa en los extractores para que cada llamada a una API deje en los logs
    de Airflow cuánto tardó y cuántos registros trajo. `P` y `R` hacen que la
    función decorada conserve sus parámetros y su tipo de retorno para mypy.
    """

    @functools.wraps(func)
    def envoltura(*args: P.args, **kwargs: P.kwargs) -> R:
        inicio = time.perf_counter()
        logger.info("Inicio de %s", func.__name__)
        try:
            resultado = func(*args, **kwargs)
        except Exception:
            logger.exception("Falló %s después de %.1f s", func.__name__, time.perf_counter() - inicio)
            raise
        cantidad = f", {len(resultado)} registros" if isinstance(resultado, Sized) else ""
        logger.info("Fin de %s en %.1f s%s", func.__name__, time.perf_counter() - inicio, cantidad)
        return resultado

    return envoltura


def crear_sesion_http(verificar_ssl: bool | str = True) -> requests.Session:
    """Sesión HTTP que reintenta errores transitorios (429 y 5xx) con espera exponencial."""
    reintentos = Retry(
        total=3,
        backoff_factor=2,
        status_forcelist=[429, 500, 502, 503, 504],
        allowed_methods=["GET"],
    )
    sesion = requests.Session()
    sesion.mount("https://", HTTPAdapter(max_retries=reintentos))
    sesion.headers["User-Agent"] = USER_AGENT
    sesion.verify = verificar_ssl
    return sesion
