"""Prueba rápida de las tres APIs con datos reales, sin Airflow ni warehouse.

Uso (desde la raíz del repo, con FRED_API_KEY en .env):
    python scripts/probar_apis.py
    python scripts/probar_apis.py --buscar reservas   # busca IDs en el catálogo del BCRA
"""

from __future__ import annotations

import argparse
import os
import sys
from datetime import date, timedelta
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "src"))

from radar_financiero.aplanar import aplanar  # noqa: E402
from radar_financiero.extract import argentinadatos, bcra, fred  # noqa: E402


def cargar_env() -> None:
    """Carga el .env en las variables de entorno (sin pisar las que ya existen)."""
    env = RAIZ / ".env"
    if env.exists():
        for linea in env.read_text(encoding="utf-8").splitlines():
            if "=" in linea and not linea.lstrip().startswith("#"):
                clave, valor = linea.split("=", 1)
                os.environ.setdefault(clave.strip(), valor.strip())


def main() -> None:
    """Punto de entrada."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--buscar", help="texto a buscar en las descripciones del catálogo del BCRA")
    args = parser.parse_args()
    cargar_env()

    hasta = date.today() - timedelta(days=1)
    desde = hasta - timedelta(days=6)
    print(f"Ventana de prueba: {desde} a {hasta}\n")

    print("== ArgentinaDatos ==")
    registros = argentinadatos.extraer_cotizaciones(["oficial", "blue"], [hasta - timedelta(days=i) for i in range(3)])
    print(aplanar("raw_argentinadatos_cotizaciones", registros), "\n")

    print("== BCRA ==")
    registros = bcra.extraer_series(["1"], desde, hasta)
    print(aplanar("raw_bcra_valores", registros), "\n")
    if args.buscar:
        catalogo = bcra.extraer_catalogo()
        for variable in catalogo:
            if args.buscar.lower() in str(variable.get("descripcion", "")).lower():
                print(f"  id={variable['idVariable']}: {variable['descripcion']} ({variable.get('periodicidad')})")
        print()

    print("== FRED ==")
    api_key = os.getenv("FRED_API_KEY")
    if not api_key:
        print("Falta FRED_API_KEY en .env")
        return
    registros = fred.extraer_observaciones(["DCOILWTICO", "DHHNGSP"], desde, hasta, api_key)
    print(aplanar("raw_fred_observaciones", registros))
    for serie in fred.extraer_metadatos(["DCOILWTICO"], api_key):
        print(f"  {serie['id']}: {serie['title']} | {serie['units']} | {serie['frequency']}")


if __name__ == "__main__":
    main()
