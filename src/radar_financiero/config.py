"""Configuración del pipeline leída de variables de entorno.

Ninguna credencial se escribe en el código: todas vienen del archivo `.env`,
que no se versiona. El repositorio incluye un `.env.example` con los nombres.
"""

from __future__ import annotations

import os
import re
from dataclasses import dataclass
from pathlib import Path

_IDENTIFICADOR_SQL = re.compile(r"^[A-Za-z0-9_]+$")
_RAIZ_REPO = Path(__file__).resolve().parents[2]


@dataclass(frozen=True)
class ConexionDB:
    """Datos de conexión a una base compatible con PostgreSQL (Redshift o Postgres)."""

    host: str
    port: int
    dbname: str
    user: str
    password: str


def _requerida(nombre: str) -> str:
    """Devuelve una variable de entorno obligatoria o falla con un mensaje claro."""
    valor = os.getenv(nombre)
    if not valor:
        raise RuntimeError(f"Falta la variable de entorno {nombre}. Revisá el archivo .env")
    return valor


def conexion_warehouse() -> ConexionDB:
    """Conexión al data warehouse (Redshift)."""
    return ConexionDB(
        host=_requerida("REDSHIFT_HOST"),
        port=int(os.getenv("REDSHIFT_PORT", "5439")),
        dbname=_requerida("REDSHIFT_DB"),
        user=_requerida("REDSHIFT_USER"),
        password=_requerida("REDSHIFT_PASSWORD"),
    )


def schema_warehouse() -> str:
    """Schema del warehouse donde se crean todas las tablas."""
    return validar_identificador(_requerida("REDSHIFT_SCHEMA"))


def conexion_config_db() -> ConexionDB:
    """Conexión a la base PostgreSQL auxiliar con el catálogo de casas e indicadores."""
    return ConexionDB(
        host=os.getenv("CONFIG_DB_HOST", "localhost"),
        port=int(os.getenv("CONFIG_DB_PORT", "5433")),
        dbname=os.getenv("CONFIG_DB_NAME", "config"),
        user=_requerida("CONFIG_DB_USER"),
        password=_requerida("CONFIG_DB_PASSWORD"),
    )


def fred_api_key() -> str:
    """API key gratuita de FRED."""
    return _requerida("FRED_API_KEY")


def bcra_verificacion_ssl() -> bool | str:
    """Certificado a usar con la API del BCRA.

    Si `BCRA_CA_BUNDLE` apunta a un archivo, se usa ese bundle de certificados.
    Si no, `requests` usa los certificados por defecto. Nunca se desactiva la
    verificación.
    """
    return os.getenv("BCRA_CA_BUNDLE") or True


def directorio_staging() -> Path:
    """Carpeta donde se guardan los Parquet de staging."""
    return Path(os.getenv("STAGING_DIR", str(_RAIZ_REPO / "data" / "staging")))


def directorio_sql() -> Path:
    """Carpeta con los scripts SQL del modelo."""
    return Path(os.getenv("SQL_DIR", str(_RAIZ_REPO / "sql")))


def validar_identificador(nombre: str) -> str:
    """Valida que un nombre de schema o tabla tenga solo letras, números y guiones bajos.

    El nombre se inserta en el texto de los scripts SQL, así que se valida
    para evitar inyección de SQL a través de la configuración.
    """
    if not _IDENTIFICADOR_SQL.match(nombre):
        raise ValueError(f"Nombre inválido para SQL: {nombre!r}")
    return nombre


def entre_comillas(nombre: str) -> str:
    """Devuelve el identificador validado y entre comillas dobles, listo para el SQL.

    Las comillas hacen falta cuando el nombre empieza con un número (por ejemplo,
    el schema `2026_valentin_kebat_schema`): sin ellas, Redshift y PostgreSQL lo
    rechazan.
    """
    return f'"{validar_identificador(nombre)}"'
