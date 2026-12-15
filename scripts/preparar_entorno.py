"""Prepara el entorno local: crea `.env`, genera el secreto de Airflow y las carpetas.

Funciona en Windows, macOS y Linux:
    python scripts/preparar_entorno.py
"""

from __future__ import annotations

import os
import secrets
import shutil
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]


def _completar(lineas: list[str], clave: str, valor: str, solo_si_vacia: bool = True) -> list[str]:
    """Asigna `valor` a `clave` en las líneas del .env."""
    resultado = []
    for linea in lineas:
        if linea.startswith(f"{clave}=") and (not solo_si_vacia or linea.strip() == f"{clave}="):
            linea = f"{clave}={valor}"
        resultado.append(linea)
    return resultado


def main() -> None:
    """Punto de entrada."""
    env = RAIZ / ".env"
    if not env.exists():
        shutil.copy(RAIZ / ".env.example", env)
        print("Creado .env a partir de .env.example")

    lineas = env.read_text(encoding="utf-8").splitlines()
    lineas = _completar(lineas, "AIRFLOW_JWT_SECRET", secrets.token_urlsafe(32))
    if hasattr(os, "getuid"):  # Linux y macOS
        lineas = _completar(lineas, "AIRFLOW_UID", str(os.getuid()), solo_si_vacia=False)
    env.write_text("\n".join(lineas) + "\n", encoding="utf-8")

    for carpeta in ["data", "logs"]:
        (RAIZ / carpeta).mkdir(exist_ok=True)

    faltan = [
        linea.split("=")[0] for linea in lineas if linea.startswith(("REDSHIFT_", "FRED_")) and linea.endswith("=")
    ]
    if faltan:
        print("Completá en .env:", ", ".join(faltan))
    else:
        print("Entorno listo. Siguiente paso: docker compose up -d --build")


if __name__ == "__main__":
    main()
