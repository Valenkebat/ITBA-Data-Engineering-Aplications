"""Pasos de extracción y carga (la E y la L de ELT). Cada función es una tarea del DAG.

Python solo extrae de las APIs, aplana las respuestas y las carga crudas en la
capa raw del warehouse. La transformación (tipos, filtros, modelo estrella,
SCD2 y tests de calidad) la hace dbt después, dentro de Redshift.

El DAG solo calcula la ventana y llama a estas funciones. Separarlas de Airflow
permite testearlas y correrlas de punta a punta sin levantar Airflow.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import Any

from radar_financiero import config, config_db, staging
from radar_financiero.aplanar import COLUMNAS_RAW, aplanar
from radar_financiero.extract import argentinadatos, bcra, fred
from radar_financiero.warehouse import conectar, ejecutar_sql, leer_sql, reemplazar

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class Ventana:
    """Rango de fechas que procesa una corrida, con ambos extremos incluidos."""

    desde: date
    hasta: date

    @property
    def fechas(self) -> list[date]:
        """Todas las fechas de la ventana."""
        return [self.desde + timedelta(days=i) for i in range((self.hasta - self.desde).days + 1)]

    @property
    def anios(self) -> list[int]:
        """Años que toca la ventana."""
        return sorted({fecha.year for fecha in self.fechas})

    @property
    def etiqueta(self) -> str:
        """Texto para nombrar archivos de staging."""
        return f"{self.desde}_{self.hasta}"


def calcular_ventana(inicio: datetime, fin: datetime, dias_reproceso: int = 0) -> Ventana:
    """Traduce el `data_interval` de Airflow a días calendario.

    El intervalo de Airflow es semiabierto, [inicio, fin). La corrida de las
    09:00 UTC del 14/12 tiene inicio el 13/12 09:00 y fin el 14/12 09:00, y
    procesa el día completo 13/12: desde la fecha de inicio hasta el día
    anterior a la fecha de fin. `dias_reproceso` extiende la ventana hacia
    atrás para recoger datos que las fuentes corrigen o publican tarde.
    """
    if dias_reproceso < 0:
        raise ValueError("dias_reproceso no puede ser negativo")
    hasta = fin.date() - timedelta(days=1)
    if hasta < inicio.date():
        raise ValueError(f"El intervalo {inicio} a {fin} no cubre un día completo")
    desde = inicio.date() - timedelta(days=dias_reproceso)
    return Ventana(desde=desde, hasta=hasta)


def _codigos(catalogo: dict[str, Any], fuente: str) -> list[str]:
    return [str(i["codigo"]) for i in catalogo["indicadores"] if i["fuente"] == fuente]


def _guardar(tabla: str, registros: list[dict[str, Any]], etiqueta: str, base: Path | None) -> str:
    """Aplana los registros y los guarda en staging como Parquet."""
    df = aplanar(tabla, registros)
    ruta = staging.ruta_parquet(base or config.directorio_staging(), tabla, etiqueta)
    logger.info("%s: %s filas a staging", tabla, len(df))
    return staging.guardar(df, ruta)


# ----------------------------------------------------------------------------- configuración


def paso_leer_configuracion(ahora: datetime | None = None) -> dict[str, Any]:
    """Lee el catálogo de la base auxiliar y fija el momento de carga de la corrida.

    `cargado_en` se calcula una sola vez acá y viaja por XCom, así todas las
    filas de la corrida quedan con el mismo valor aunque alguna tarea se
    reintente más tarde.
    """
    ahora = ahora or datetime.now(UTC)
    catalogo = config_db.leer_catalogo(config.conexion_config_db())
    return {**catalogo, "cargado_en": ahora.replace(tzinfo=None).isoformat(timespec="seconds")}


# ----------------------------------------------------------------------------- extracción (E)


def paso_extraer_dolar(ventana: Ventana, catalogo: dict[str, Any], base: Path | None = None) -> str:
    """Pide la cotización de cada casa para cada día de la ventana, fines de semana incluidos.

    Qué días tienen mercado lo decide dbt con los feriados y el catálogo de casas.
    """
    casas = [c["casa"] for c in catalogo["casas"]]
    registros = argentinadatos.extraer_cotizaciones(casas, ventana.fechas)
    return _guardar("raw_argentinadatos_cotizaciones", registros, ventana.etiqueta, base)


def paso_extraer_feriados(ventana: Ventana, base: Path | None = None) -> str:
    """Pide los feriados nacionales de los años que toca la ventana."""
    registros = argentinadatos.extraer_feriados(ventana.anios)
    etiqueta = "_".join(str(anio) for anio in ventana.anios)
    return _guardar("raw_argentinadatos_feriados", registros, etiqueta, base)


def paso_extraer_bcra(ventana: Ventana, catalogo: dict[str, Any], base: Path | None = None) -> str:
    """Pide los valores de las variables del BCRA de la ventana."""
    registros = bcra.extraer_series(_codigos(catalogo, "bcra"), ventana.desde, ventana.hasta)
    return _guardar("raw_bcra_valores", registros, ventana.etiqueta, base)


def paso_extraer_fred(
    ventana: Ventana, catalogo: dict[str, Any], base: Path | None = None, api_key: str | None = None
) -> str:
    """Pide las observaciones de las series de FRED de la ventana."""
    registros = fred.extraer_observaciones(
        _codigos(catalogo, "fred"), ventana.desde, ventana.hasta, api_key or config.fred_api_key()
    )
    return _guardar("raw_fred_observaciones", registros, ventana.etiqueta, base)


def paso_extraer_catalogo_bcra(catalogo: dict[str, Any], base: Path | None = None) -> str:
    """Pide el catálogo completo de variables del BCRA (alimenta la SCD2 de indicadores)."""
    registros = bcra.extraer_catalogo() if _codigos(catalogo, "bcra") else []
    return _guardar("raw_bcra_catalogo", registros, catalogo["cargado_en"][:10], base)


def paso_extraer_series_fred(catalogo: dict[str, Any], base: Path | None = None, api_key: str | None = None) -> str:
    """Pide los metadatos de las series de FRED (alimentan la SCD2 de indicadores)."""
    ids = _codigos(catalogo, "fred")
    registros = fred.extraer_metadatos(ids, api_key or config.fred_api_key()) if ids else []
    return _guardar("raw_fred_series", registros, catalogo["cargado_en"][:10], base)


# ----------------------------------------------------------------------------- carga (L)


def _reglas_de_reemplazo(ventana: Ventana, catalogo: dict[str, Any]) -> dict[str, tuple[str, dict[str, Any]]]:
    """Qué filas de cada tabla raw reemplaza la corrida.

    Las series temporales reemplazan solo la ventana extraída; los catálogos se
    reemplazan completos porque representan el estado actual. Las fechas raw
    son texto ISO (`YYYY-MM-DD`), así que se comparan como texto.
    """
    ventana_texto = {"desde": ventana.desde.isoformat(), "hasta": ventana.hasta.isoformat()}
    anios = {"inicio": f"{ventana.anios[0]}-01-01", "fin": f"{ventana.anios[-1]}-12-31"}
    reglas: dict[str, tuple[str, dict[str, Any]]] = {
        "raw_argentinadatos_cotizaciones": (
            "fecha BETWEEN %(desde)s AND %(hasta)s AND casa IN %(casas)s",
            {**ventana_texto, "casas": tuple(c["casa"] for c in catalogo["casas"])},
        ),
        "raw_argentinadatos_feriados": ("fecha BETWEEN %(inicio)s AND %(fin)s", anios),
        "raw_bcra_catalogo": ("1 = 1", {}),
        "raw_fred_series": ("1 = 1", {}),
    }
    if ids_bcra := tuple(_codigos(catalogo, "bcra")):
        reglas["raw_bcra_valores"] = (
            "fecha BETWEEN %(desde)s AND %(hasta)s AND idvariable IN %(ids)s",
            {**ventana_texto, "ids": ids_bcra},
        )
    if ids_fred := tuple(_codigos(catalogo, "fred")):
        reglas["raw_fred_observaciones"] = (
            "observation_date BETWEEN %(desde)s AND %(hasta)s AND series_id IN %(ids)s",
            {**ventana_texto, "ids": ids_fred},
        )
    return reglas


def paso_cargar_raw(
    ventana: Ventana,
    catalogo: dict[str, Any],
    rutas: dict[str, str],
    cfg: config.ConexionDB | None = None,
    schema: str | None = None,
) -> None:
    """Carga los Parquet de staging y el catálogo de la base auxiliar a la capa raw.

    Todo va en una sola transacción: si una tabla falla, no queda ninguna a medias.
    Repetir la corrida borra lo que cargó la vez anterior en su ventana y lo
    vuelve a insertar, así que no duplica.
    """
    schema = schema or config.schema_warehouse()
    cargado_en = datetime.fromisoformat(catalogo["cargado_en"])
    reglas = _reglas_de_reemplazo(ventana, catalogo)
    tablas = {tabla: staging.leer(ruta) for tabla, ruta in rutas.items()}
    tablas["raw_config_casas"] = aplanar("raw_config_casas", catalogo["casas"])
    tablas["raw_config_indicadores"] = aplanar("raw_config_indicadores", catalogo["indicadores"])
    reglas["raw_config_casas"] = ("1 = 1", {})
    reglas["raw_config_indicadores"] = ("1 = 1", {})

    with conectar(cfg or config.conexion_warehouse()) as conn:
        ejecutar_sql(conn, leer_sql("00_raw_ddl.sql", schema))
        for tabla, df in tablas.items():
            if tabla not in reglas:
                logger.info("%s: sin indicadores configurados, no se carga", tabla)
                continue
            condicion, params = reglas[tabla]
            columnas = [*COLUMNAS_RAW[tabla], "_cargado_en"]
            filas = reemplazar(conn, schema, tabla, df.assign(_cargado_en=cargado_en), columnas, condicion, params)
            logger.info("%s: %s filas cargadas", tabla, filas)
