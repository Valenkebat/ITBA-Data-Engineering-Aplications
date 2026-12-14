"""Aplanado de las respuestas de las APIs a las tablas raw.

No transforma los datos: cada registro queda como una fila, con los nombres de
campo de la API en minúscula y todos los valores como texto. Los tipos, los
filtros y las reglas de negocio los aplica dbt dentro del warehouse.
"""

from __future__ import annotations

import math
from typing import Any

import pandas as pd

# Columnas de cada tabla raw, en el orden de sql/00_raw_ddl.sql.
COLUMNAS_RAW: dict[str, list[str]] = {
    "raw_argentinadatos_cotizaciones": ["casa", "compra", "venta", "fecha"],
    "raw_argentinadatos_feriados": ["fecha", "tipo", "nombre"],
    "raw_bcra_valores": ["idvariable", "fecha", "valor"],
    "raw_bcra_catalogo": [
        "idvariable",
        "descripcion",
        "categoria",
        "tiposerie",
        "periodicidad",
        "unidadexpresion",
        "moneda",
        "primerfechainformada",
        "ultfechainformada",
        "ultvalorinformado",
    ],
    "raw_fred_observaciones": [
        "series_id",
        "observation_date",
        "observation_value",
        "realtime_start",
        "realtime_end",
    ],
    "raw_fred_series": [
        "id",
        "title",
        "units",
        "frequency",
        "seasonal_adjustment",
        "observation_start",
        "observation_end",
        "last_updated",
    ],
    "raw_config_casas": ["casa", "nombre", "descripcion", "cotiza_todos_los_dias"],
    "raw_config_indicadores": ["indicador_id", "fuente", "codigo", "nombre_corto"],
}

# `date` y `value` son palabras reservadas en SQL.
RENOMBRES: dict[str, dict[str, str]] = {
    "raw_fred_observaciones": {"date": "observation_date", "value": "observation_value"},
}


def _a_texto(valor: Any) -> str | None:
    """Convierte un valor a texto, dejando los vacíos como `None` (NULL en la base)."""
    if valor is None or (isinstance(valor, float) and math.isnan(valor)):
        return None
    return str(valor)


def aplanar(tabla: str, registros: list[dict[str, Any]]) -> pd.DataFrame:
    """Convierte una lista de registros de la API en un DataFrame con las columnas de la tabla raw.

    Los campos que la API no trae quedan vacíos y los que trae de más se ignoran,
    así un cambio menor en la respuesta no rompe la carga.
    """
    columnas = COLUMNAS_RAW[tabla]
    filas = [{clave.lower(): valor for clave, valor in registro.items()} for registro in registros]
    df = pd.DataFrame(filas).rename(columns=RENOMBRES.get(tabla, {})).reindex(columns=columnas)
    if df.empty:
        return pd.DataFrame({columna: pd.Series(dtype="object") for columna in columnas})
    return df.astype(object).map(_a_texto)
