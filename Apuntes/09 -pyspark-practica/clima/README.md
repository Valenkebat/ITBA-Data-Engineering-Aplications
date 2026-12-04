# clima

Pipeline de datos de clima horario de ciudades argentinas, con arquitectura
medallion (bronze → silver → gold) procesada con **PySpark**.

Los datos vienen de [Open-Meteo](https://open-meteo.com/), una API de clima
gratuita que no necesita registro ni API key.

## Flujo

```
Open-Meteo ──▶ data/raw/*.csv ──▶ bronze ──▶ silver ──▶ gold
   (clima)        (CSV crudo)     (Parquet)   (Parquet)   (Parquet)
```

| Paso | Archivo | Qué hace |
|---|---|---|
| Ingesta | `__init__.py`, `utils.py` | Consulta la API y guarda un CSV nuevo por corrida en `data/raw/` |
| Bronze | `bronze.py` | Lee todos los CSV con un schema explícito y los guarda en Parquet |
| Silver | `silver.py` | Tipos, limpieza, descarta el pronóstico, deduplica y guarda particionado por fecha |
| Gold | `gold.py` | Dos tablas agregadas listas para consumir |

Cada capa reescribe su tabla completa en cada corrida (`mode("overwrite")`).

### Bronze
- Lee todos los CSV de `data/raw/` con un schema escrito a mano (`RAW_SCHEMA`):
  números como `DOUBLE` y horas como `TIMESTAMP`. Un valor que no se puede
  convertir queda nulo.
- Agrega `source_file`: de qué CSV vino cada fila.
- Cada fila ya trae `consultado` desde la ingesta: cuándo se consultó la API, en hora argentina.

### Silver
- Saca los espacios de la ciudad y descarta filas sin ciudad, hora o temperatura
  (incluye los valores que bronze no pudo convertir).
- Descarta el **pronóstico**: la API también devuelve horas futuras, y silver
  se queda solo con las que ya habían pasado al momento de la consulta.
- **Deduplica:** cada consulta trae los últimos días, así que una misma hora
  aparece en varios CSV. Se queda con la de la consulta más reciente
  (window function).
- Agrega `fecha` y `llovio`.
- Se guarda con `partitionBy("fecha")`: una carpeta por día.

### Gold
- `clima_diario`: por ciudad y día, temperatura mínima, máxima y promedio, y lluvia total.
- `resumen_por_ciudad`: por ciudad, todo el período.

## Requisitos

- Python 3.14 y [uv](https://docs.astral.sh/uv/).
- **Java 17 o 21**: PySpark corre sobre la JVM. Para verificarlo: `java -version`.

## Uso

```bash
uv sync

uv run clima          # consulta la API y guarda un CSV en data/raw/
uv run clima-bronze   # carga los CSV nuevos en bronze
uv run clima-silver   # limpia y reescribe silver
uv run clima-gold     # arma las tablas de gold y muestra un resumen
```

Conviene correr `uv run clima` varias veces (por ejemplo, una vez por hora)
antes de bronze: así se acumulan cargas y se ve la deduplicación en silver.

Para guardar los datos en otra carpeta: `DATA_DIR=/otra/ruta uv run clima-bronze`.

### Con Docker

No hace falta instalar Python, uv ni Java: la imagen trae Java 21 y las
dependencias de `uv.lock`. En Windows evita además el problema de
`winutils.exe` / `HADOOP_HOME`, porque Spark corre sobre Linux.

```bash
docker compose up --build                   # ingesta -> bronze -> silver -> gold
docker compose run --rm clima clima-bronze  # una sola etapa
```

Las etapas corren en orden y se corta si alguna falla. `data/` se monta como
volumen, así que los CSV y los Parquet quedan en la máquina local.

## Calidad

```bash
uv run ruff check .
uv run ruff format --check .
uv run mypy src
uv run pytest
```

Los tests de bronze, silver y gold usan una SparkSession local
(`tests/conftest.py`), así que también necesitan Java.
