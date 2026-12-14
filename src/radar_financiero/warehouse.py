"""Acceso al data warehouse (Redshift).

Se usa `psycopg2` porque Redshift habla el protocolo de PostgreSQL. Eso permite
correr los tests de punta a punta contra un PostgreSQL local con el mismo código.
"""

from __future__ import annotations

from collections.abc import Iterator, Mapping
from contextlib import contextmanager
from pathlib import Path
from typing import Any

import pandas as pd
import psycopg2
from psycopg2.extensions import connection
from psycopg2.extras import execute_values

from radar_financiero.config import ConexionDB, directorio_sql, entre_comillas


@contextmanager
def conectar(cfg: ConexionDB) -> Iterator[connection]:
    """Abre una conexión y la usa como una única transacción.

    Si todo sale bien hace commit; si algo falla hace rollback, así una carga a
    medias nunca queda visible.
    """
    conn = psycopg2.connect(
        host=cfg.host,
        port=cfg.port,
        dbname=cfg.dbname,
        user=cfg.user,
        password=cfg.password,
        connect_timeout=30,
    )
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def leer_sql(nombre: str, schema: str, directorio: Path | None = None) -> str:
    """Lee un script de la carpeta `sql/` y reemplaza `__SCHEMA__` por el schema, entre comillas."""
    texto = ((directorio or directorio_sql()) / nombre).read_text(encoding="utf-8")
    return texto.replace("__SCHEMA__", entre_comillas(schema))


def ejecutar_sql(conn: connection, sql: str, params: Mapping[str, Any] | None = None) -> None:
    """Ejecuta un script SQL, que puede tener varias sentencias."""
    with conn.cursor() as cursor:
        cursor.execute(sql, params)


def consultar_fila(conn: connection, sql: str, params: Mapping[str, Any] | None = None) -> tuple[Any, ...]:
    """Ejecuta una consulta y devuelve la primera fila."""
    with conn.cursor() as cursor:
        cursor.execute(sql, params)
        fila = cursor.fetchone()
    if fila is None:
        raise RuntimeError("La consulta no devolvió filas")
    return tuple(fila)


def _a_filas(df: pd.DataFrame, columnas: list[str]) -> list[tuple[Any, ...]]:
    """Convierte el DataFrame a tuplas de tipos de Python, con `None` en lugar de NaN."""
    datos = df[columnas].astype(object)
    datos = datos.where(datos.notna(), None)
    return [tuple(fila) for fila in datos.itertuples(index=False, name=None)]


def reemplazar(
    conn: connection,
    schema: str,
    tabla: str,
    df: pd.DataFrame,
    columnas: list[str],
    condicion: str,
    params: Mapping[str, Any],
) -> int:
    """Borra las filas que cubre la corrida e inserta las nuevas.

    Es lo que hace idempotente la carga: correr dos veces la misma ventana
    borra lo que cargó la primera vez y vuelve a insertar lo mismo, sin
    duplicar. Va dentro de la transacción de `conectar`.
    """
    tabla_completa = f"{entre_comillas(schema)}.{entre_comillas(tabla)}"
    with conn.cursor() as cursor:
        cursor.execute(f"DELETE FROM {tabla_completa} WHERE {condicion}", params)
        if not df.empty:
            execute_values(
                cursor,
                f"INSERT INTO {tabla_completa} ({', '.join(columnas)}) VALUES %s",
                _a_filas(df, columnas),
                page_size=1000,
            )
    return len(df)
