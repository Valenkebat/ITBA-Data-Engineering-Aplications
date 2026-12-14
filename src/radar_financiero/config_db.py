"""Lectura del catálogo en la base PostgreSQL auxiliar.

Qué casas de cambio y qué indicadores sigue el pipeline se define en tablas, no
en el código: para sumar un indicador alcanza con insertar una fila.
"""

from __future__ import annotations

from typing import Any

from radar_financiero.config import ConexionDB
from radar_financiero.warehouse import conectar

CONSULTA_CASAS = """
    SELECT casa, nombre, descripcion, cotiza_todos_los_dias
    FROM catalogo.casas_dolar
    WHERE activa
    ORDER BY casa
"""

CONSULTA_INDICADORES = """
    SELECT indicador_id, fuente, codigo, nombre_corto
    FROM catalogo.indicadores
    WHERE activo
    ORDER BY indicador_id
"""


def leer_catalogo(cfg: ConexionDB) -> dict[str, list[dict[str, Any]]]:
    """Devuelve las casas y los indicadores activos."""
    with conectar(cfg) as conn, conn.cursor() as cursor:
        cursor.execute(CONSULTA_CASAS)
        casas = [
            {"casa": c, "nombre": n, "descripcion": d, "cotiza_todos_los_dias": t} for c, n, d, t in cursor.fetchall()
        ]
        cursor.execute(CONSULTA_INDICADORES)
        indicadores = [
            {"indicador_id": i, "fuente": f, "codigo": c, "nombre_corto": n} for i, f, c, n in cursor.fetchall()
        ]
    if not casas or not indicadores:
        raise ValueError("El catálogo no tiene casas o indicadores activos")
    return {"casas": casas, "indicadores": indicadores}
