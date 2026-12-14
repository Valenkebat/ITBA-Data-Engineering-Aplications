"""Staging en Parquet: un archivo por fuente y ventana.

Cada corrida sobrescribe el archivo de su ventana, así que repetirla no deja
archivos duplicados.
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd


def ruta_parquet(base: Path, fuente: str, etiqueta: str) -> Path:
    """Ruta del Parquet de una fuente, por ejemplo `staging/dolar/ventana=2026-12-10_2026-12-13/`."""
    return base / fuente / f"ventana={etiqueta}" / "datos.parquet"


def guardar(df: pd.DataFrame, ruta: Path) -> str:
    """Guarda el DataFrame y devuelve la ruta como texto (para pasarla por XCom)."""
    ruta.parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(ruta, index=False)
    return str(ruta)


def leer(ruta: str) -> pd.DataFrame:
    """Lee un Parquet de staging."""
    return pd.read_parquet(ruta)
