# Radar financiero AR

Pipeline ELT diario que junta las cotizaciones del dólar en Argentina, variables del Banco Central y precios internacionales de petróleo, gas y acciones, y los modela en un data warehouse para responder preguntas como:

- ¿Cuál es la brecha entre el dólar oficial y el blue, el MEP o el contado con liquidación, día por día?
- ¿Cuánto cuesta un barril de petróleo en pesos, al tipo de cambio oficial y al financiero?
- ¿Cómo se movieron las reservas del BCRA mientras cambiaba la brecha?

Python extrae los datos y los carga crudos en Redshift; dbt los transforma dentro del warehouse. Airflow 3 orquesta una corrida diaria incremental e idempotente, todo se levanta con Docker Compose y se testea en CI.

> Video de la defensa: https://youtu.be/G4sJb8o9TcA

## Índice

- [Arquitectura](#arquitectura)
- [Fuentes de datos](#fuentes-de-datos)
- [Cómo correrlo](#cómo-correrlo)
- [El DAG](#el-dag)
- [Capas y modelo de datos](#capas-y-modelo-de-datos)
- [Calidad y tests](#calidad-y-tests)
- [Decisiones de diseño](#decisiones-de-diseño)
- [Qué incluye](#qué-incluye)
- [Estructura del repositorio](#estructura-del-repositorio)
- [Limitaciones y próximos pasos](#limitaciones-y-próximos-pasos)

## Arquitectura

```mermaid
flowchart LR
    subgraph Fuentes
        AD[ArgentinaDatos<br/>dólar y feriados]
        BCRA[BCRA<br/>variables monetarias]
        FRED[FRED<br/>petróleo, gas, S&P 500]
        CFG[(PostgreSQL auxiliar<br/>catálogo)]
    end
    subgraph "Extracción y carga (Python)"
        EX[Extraer y aplanar] --> STG[(Parquet<br/>staging)]
    end
    subgraph "Redshift"
        RAW[Capa raw<br/>texto, sin transformar]
        subgraph "Transformación (dbt)"
            S[staging] --> I[intermediate] --> SN[snapshot SCD2] --> M[dimensiones, hechos y marts]
            T{{tests de calidad}}
        end
    end
    AD & BCRA & FRED & CFG --> EX
    STG --> RAW --> S
```

1. **Extraer (E):** cada corrida pide a las APIs solo las fechas de su ventana.
2. **Cargar (L):** las respuestas se aplanan (una fila por registro, todo como texto), pasan por un Parquet de staging y se cargan tal cual a la capa raw de Redshift, reemplazando la ventana.
3. **Transformar (T):** `dbt build` construye, dentro de Redshift, los modelos de staging (tipos y limpieza), intermediate (reglas de negocio), el snapshot SCD2, el modelo estrella y los marts, y corre los tests de calidad. Si un test falla, los modelos que dependen de él no se construyen.

## Fuentes de datos

| Fuente | Qué aporta | Endpoint | Filtro temporal | Auth |
|---|---|---|---|---|
| [ArgentinaDatos](https://argentinadatos.com) | Compra y venta del dólar oficial, mayorista, blue, MEP, CCL y cripto; feriados nacionales | `GET /v1/cotizaciones/dolares/{casa}/{YYYY/MM/DD}` y `GET /v1/feriados/{año}` | Fecha en el path | No |
| [BCRA, Estadísticas Monetarias v4.0](https://www.bcra.gob.ar/apis-banco-central/) | Reservas internacionales y tipo de cambio minorista y mayorista de referencia | `GET /estadisticas/v4.0/monetarias/{id}` | `desde`, `hasta` | No |
| [FRED](https://fred.stlouisfed.org/docs/api/fred/) | Petróleo WTI y Brent, gas Henry Hub, S&P 500 | `GET /fred/series/observations` | `observation_start`, `observation_end` | API key gratuita |
| PostgreSQL auxiliar | Qué casas e indicadores se siguen, y qué casas cotizan todos los días | [`config_db/init.sql`](config_db/init.sql) | No aplica | Usuario del compose |

Los metadatos de cada indicador (nombre, unidad, frecuencia) salen del catálogo del BCRA (`GET /estadisticas/v4.0/monetarias`) y de `GET /fred/series`, y alimentan la dimensión SCD2.

La exploración de las APIs que justificó estas decisiones está en una notebook aparte.

## Cómo correrlo

**Requisitos:** Docker Desktop y Python 3.12 (solo para los scripts y los tests locales).

```bash
# 1. Crear .env, generar el secreto de Airflow y las carpetas data/ y logs/
python scripts/preparar_entorno.py

# 2. Completar en .env las credenciales de Redshift y la FRED_API_KEY
#    (la key se pide gratis en https://fredaccount.stlouisfed.org/apikeys).
#    El schema de REDSHIFT_SCHEMA tiene que existir; las tablas las crean Python y dbt.

# 3. Opcional: probar las APIs con datos reales antes de levantar Airflow
pip install -r requirements.txt
python scripts/probar_apis.py

# 4. Levantar Airflow (con dbt adentro), su base de metadatos y la base auxiliar
docker compose up -d --build
```

Después:

1. Abrir la UI en http://localhost:8080 (sin login: la configuración es solo para desarrollo local).
2. Activar el DAG `radar_financiero` y dispararlo con **Trigger**.
3. Para cargar historia, un backfill:

   ```bash
   docker compose exec airflow-scheduler airflow backfill create \
       --dag-id radar_financiero --from-date 2025-10-01 --to-date 2025-12-31
   ```

Con `make` instalado (Linux, macOS, WSL o Git Bash) están los atajos `make setup`, `make up`, `make check`, `make e2e`, `make dbt-build`, `make dbt-docs` y `make backfill DESDE=... HASTA=...`.

**Para sumar un indicador** sin tocar código, se inserta una fila en la base auxiliar:

```bash
docker compose exec config-db psql -U config -d config -c \
  "INSERT INTO catalogo.indicadores VALUES ('bcra_7', 'bcra', '7', 'Tasa BADLAR', TRUE);"
```

## El DAG

```mermaid
flowchart LR
    A[leer_configuracion] --> B[extraer_dolar] & C[extraer_feriados] & D[extraer_bcra] & E[extraer_fred] & F[extraer_catalogo_bcra] & G[extraer_series_fred]
    B & C & D & E & F & G --> H[cargar_raw] --> I[dbt_build]
```

| Tarea | Qué hace |
|---|---|
| `leer_configuracion` | Lee casas e indicadores activos de la base auxiliar y fija el momento de carga de la corrida |
| `extraer_*` | Cada una llama a una API, aplana la respuesta y la guarda en Parquet. Corren en paralelo |
| `cargar_raw` | Crea las tablas raw si no existen y reemplaza la ventana de cada una, en una sola transacción |
| `dbt_build` | Corre `dbt build`: modelos, snapshot y tests, en el orden del linaje |

**Programación:** todos los días a las 09:00 UTC, procesando el día anterior completo.

**Ventana:** se calcula a partir del `data_interval` de cada corrida. La Airflow Variable `radar_dias_reproceso` (por defecto 7) la extiende hacia atrás para recoger datos que las fuentes publican tarde o corrigen. El valor sale de medir la frescura de cada fuente: las series de petróleo y gas de FRED llegaron con hasta 6 días de atraso, y el BCRA publica las reservas con 3 días hábiles de demora. Se cambia desde la UI (Admin → Variables) sin tocar código.

**Idempotencia:** la carga borra lo que cubre su ventana en cada tabla raw e inserta lo nuevo, dentro de una misma transacción. dbt reconstruye las tablas del modelo a partir de toda la capa raw. Correr dos veces el mismo día deja exactamente los mismos datos.

**Reintentos:** 2 por tarea, con 5 minutos de espera. Además, las llamadas HTTP reintentan errores 429 y 5xx con espera exponencial.

## Capas y modelo de datos

| Capa | Dónde | Qué hace | Materialización |
|---|---|---|---|
| Raw | [`sql/00_raw_ddl.sql`](sql/00_raw_ddl.sql) | Lo que respondió cada API, aplanado y como texto. Incluye fines de semana, el `"."` de FRED, todo | Tablas que carga Python |
| Staging | [`dbt/models/staging/`](dbt/models/staging/) | Tipos, nombres del proyecto y una fila por clave (la carga más reciente) | Vistas |
| Intermediate | [`dbt/models/intermediate/`](dbt/models/intermediate/) | Reglas de negocio: días con mercado, unión de BCRA y FRED, metadatos unificados | Vistas |
| Snapshot | [`dbt/snapshots/`](dbt/snapshots/) | Historial de versiones de cada indicador (SCD2) | Tabla de dbt |
| Marts | [`dbt/models/marts/`](dbt/models/marts/) | Dimensiones, hechos y marts de consumo | Tablas |

```mermaid
erDiagram
    dim_fecha ||--o{ fact_cotizacion_dolar : fecha
    dim_casa ||--o{ fact_cotizacion_dolar : casa
    dim_fecha ||--o{ fact_indicador_diario : fecha
    dim_indicador ||--o{ fact_indicador_diario : indicador_sk

    fact_cotizacion_dolar {
        date fecha
        varchar casa
        float compra
        float venta
        float spread_pct
    }
    fact_indicador_diario {
        date fecha
        varchar indicador_sk
        varchar indicador_id
        float valor
    }
    dim_indicador {
        varchar indicador_sk PK
        varchar indicador_id
        varchar fuente
        varchar nombre
        varchar unidad
        varchar frecuencia
        date valido_desde
        date valido_hasta
        bool es_actual
    }
    dim_casa {
        varchar casa PK
        varchar nombre
        bool cotiza_todos_los_dias
    }
    dim_fecha {
        date fecha PK
        int anio
        int mes
        varchar nombre_dia
        bool es_fin_de_semana
        bool es_feriado
    }
```

### Hechos y granularidad

- **`fact_cotizacion_dolar`:** una fila por casa de cambio y día con mercado. Incluye el spread entre compra y venta.
- **`fact_indicador_diario`:** una fila por indicador y día. Junta BCRA y FRED en una sola tabla porque comparten la misma forma (fecha, indicador, valor); lo que los distingue vive en `dim_indicador`.

### Días sin mercado

Los fines de semana y feriados, ArgentinaDatos responde con el último valor hábil repetido: en la historia, el sábado repite al viernes en el 96 a 98 % de los casos y el domingo en el 100 %, salvo el dólar cripto, que cotiza todos los días. La capa raw guarda todo lo que llegó; el modelo [`int_cotizaciones_con_mercado`](dbt/models/intermediate/int_cotizaciones_con_mercado.sql) descarta esos días usando los feriados y la columna `cotiza_todos_los_dias` de la base auxiliar. Cargarlos sesgaría promedios y conteos.

### SCD2 con un snapshot de dbt

Las APIs a veces cambian cómo describen una serie: el nombre, la unidad o la frecuencia. El snapshot [`snap_indicadores`](dbt/snapshots/snap_indicadores.yml) usa la estrategia `check`: en cada corrida compara esas tres columnas con la versión vigente y, si cambió alguna, cierra la versión anterior y abre una nueva.

[`dim_indicador`](dbt/models/marts/dim_indicador.sql) convierte ese historial en la dimensión:

- Cada versión vale en `[valido_desde, valido_hasta)`. La actual tiene `valido_hasta = 9999-12-31` y `es_actual = TRUE`.
- La primera versión de un indicador vale desde `1900-01-01`, para que los datos históricos cargados por backfill también tengan una versión.
- `indicador_sk` es la clave que genera dbt para cada versión (`dbt_scd_id`).
- Cada hecho se asocia a la versión vigente en su fecha ("as-was"); el mart de activos describe cada serie con su versión actual ("as-is").

### Data marts

- **`mart_brecha_diaria`:** una fila por día con la venta de cada dólar y la brecha porcentual del blue, MEP y CCL contra el oficial.
- **`mart_activos_en_pesos`:** precio de los activos cotizados en dólares (petróleo y gas) convertido a pesos con el dólar oficial y con el CCL del mismo día. Excluye índices como el S&P 500.

Ejemplo:

```sql
SELECT fecha, oficial_venta, blue_venta, ROUND(brecha_blue_pct, 1) AS brecha_blue
FROM <schema>.mart_brecha_diaria
ORDER BY fecha DESC
LIMIT 10;
```

`make dbt-docs` genera la documentación de dbt con el linaje completo de modelos.

## Calidad y tests

**Tests de dbt** (corren en cada `dbt build`; si uno falla, lo que depende de él no se construye):

| Test | Dónde | Qué controla |
|---|---|---|
| `combinacion_unica` (propio) | Staging, intermediate y hechos | Que la clave del grano no se repita (por ejemplo, casa + fecha) |
| `entre` (propio) | Precios y spread | Precios entre 0,01 y 1.000.000; spread entre -1 % y +20 %. El rango sale de la historia: en el último año el spread fue de -0,61 % a 3,8 %, y hubo spreads reales de hasta 17 % (CCL, octubre de 2023) |
| `consistencia_argentinadatos_bcra` (propio) | Hechos | El oficial y el mayorista no pueden diferir más de 1 % del minorista (ID 4) y el mayorista de referencia (ID 5) del BCRA. En la exploración la diferencia fue de 0,08 % de mediana y 0,33 % de máximo |
| `indicadores_sin_version` (propio) | Hechos | Que ningún valor se pierda en el JOIN con la dimensión SCD2 |
| `not_null`, `unique`, `accepted_values`, `relationships` | Todas las capas | Claves, valores permitidos e integridad entre hechos y dimensiones |

No se exige que los valores de los indicadores sean positivos: el WTI cerró en negativo en abril de 2020.

**Tests de Python:**

| Tipo | Qué cubre | Dónde corre |
|---|---|---|
| Unitarios | Extractores (con una sesión HTTP falsa), aplanado, ventanas y reglas de carga | Local y CI |
| DAG | Tareas, dependencias y timetable | Local (requiere Airflow) |
| De punta a punta | Carga con Python + `dbt build` contra PostgreSQL: modelo, marts, idempotencia, SCD2 y un test de calidad que falla | Local (`make e2e`) y CI |

**CI** ([`.github/workflows/ci.yaml`](.github/workflows/ci.yaml)) corre en cada Pull Request:

1. `ruff` (lint, orden de imports y docstrings) y `ruff format --check`.
2. `mypy` en modo estricto sobre `src/`.
3. Tests unitarios.
4. Tests de punta a punta: carga y `dbt build` contra un PostgreSQL de servicio.
5. `gitleaks` para detectar credenciales en el historial.

## Decisiones de diseño

**ELT y no ETL.** Python no transforma: guarda en raw exactamente lo que respondió cada API. Así se puede reprocesar cualquier regla (por ejemplo, el filtro de días sin mercado) sin volver a llamar a las APIs, y queda trazabilidad de qué llegó de cada fuente. La transformación corre en Redshift, que es donde está la capacidad de cómputo.

**Raw como texto.** Las columnas raw son `VARCHAR`: si una API cambia un tipo o manda un valor raro, la carga no falla y el problema aparece en los tests de dbt, con el dato crudo disponible para investigar.

**dbt para la T.** Da linaje entre modelos, tests declarativos, documentación y SCD2 nativa con snapshots, en lugar de scripts SQL ordenados a mano.

**dbt en un entorno virtual aparte.** dbt y Airflow tienen dependencias que chocan. En la imagen, dbt se instala en `/home/airflow/dbt-venv` y la tarea `dbt_build` lo llama por su ruta.

**Una sola tarea de dbt.** `dbt build` resuelve el orden de modelos, snapshot y tests por su cuenta. Mostrar cada modelo como tarea de Airflow (por ejemplo, con Cosmos) sumaría una dependencia sin cambiar el resultado.

**Airflow 3 con un timetable de intervalos.** En Airflow 3, un `schedule` con un cron simple genera corridas sin intervalo (inicio y fin iguales). El DAG usa `CronDataIntervalTimetable` para tener intervalos diarios contiguos y poder usar `data_interval_start` y `data_interval_end`.

**Borrar e insertar para la idempotencia de la carga.** Es la forma más simple de que repetir una ventana no duplique datos, y funciona igual en Redshift y en PostgreSQL.

**Modelo reconstruido en cada corrida.** Las tablas de dbt son `table` y se rehacen a partir de toda la capa raw. Con el volumen de este pipeline (miles de filas) tarda segundos y no hay estado que pueda quedar inconsistente. Con más volumen, los hechos pasarían a materialización `incremental`.

**SQL compatible con Redshift y PostgreSQL.** Los modelos usan SQL estándar (nada de `QUALIFY`, `MERGE` ni funciones exclusivas), y `profiles.yml` tiene un target para cada motor. Así los tests de punta a punta corren contra PostgreSQL con los mismos modelos que en producción.

**Configuración en una base auxiliar.** Qué casas e indicadores se siguen es información de negocio, no de código. Se copia a raw en cada corrida para que dbt la use.

**Catálogo del BCRA paginado.** Tiene más de 4000 variables y la API devuelve como máximo 3000 por pedido: el extractor pide páginas con `offset` hasta completar el total que informa `metadata.resultset.count`.

**Todo en UTC.** Las tres fuentes trabajan con fechas; usar UTC en todo el pipeline evita corrimientos de un día.

**Credenciales.** Todas salen de `.env`, que no se versiona; dbt las lee de las mismas variables de entorno. Los errores de FRED se reescriben para no incluir la URL, porque contiene la API key y terminaría en los logs. La verificación SSL nunca se desactiva.

**LocalExecutor.** Alcanza para un DAG diario con pocas tareas y evita sumar Redis y workers al compose.

## Qué incluye

**Modelado y datos**

- Tabla SCD2: `dim_indicador`, construida con un snapshot de dbt.
- Esquema estrella: dos tablas de hechos con granularidad definida y tres dimensiones.
- ELT en capas: raw (Python), staging, intermediate y marts (dbt), con la transformación dentro del warehouse.
- Múltiples fuentes: ArgentinaDatos, BCRA y FRED combinadas en el modelo y en los marts.
- Base SQL auxiliar: PostgreSQL en el compose con el catálogo que lee el pipeline.
- Data marts: `mart_brecha_diaria` y `mart_activos_en_pesos`.

**Calidad y operación**

- Tests de punta a punta: carga y `dbt build` contra una base PostgreSQL de prueba, en CI.
- Checks de calidad propios: tests genéricos y singulares de dbt que frenan el pipeline.
- Airflow Variable `radar_dias_reproceso` para la ventana de reproceso.

**Ingeniería de software**

- Typing en todo `src/`, chequeado con `mypy --strict` en CI.
- Docstrings en todas las funciones públicas, chequeadas con las reglas `D` de `ruff` en CI.
- Decorador propio `@registrar_ejecucion` ([`utils.py`](src/radar_financiero/utils.py)) que registra duración, registros y errores de cada extracción.
- `Makefile` con `make up`, `make test`, `make check`, `make dbt-build` y más.
- Secret scanning con `gitleaks` en CI y en `pre-commit`.
- Linting con `ruff` en CI.
- Historial de Pull Requests con descripción y CI en verde.

## Estructura del repositorio

```
├── dags/radar_financiero_dag.py     DAG de Airflow: tareas y dependencias
├── src/radar_financiero/            Extracción y carga (EL) en Python
│   ├── extract/                     Un módulo por API (argentinadatos, bcra, fred)
│   ├── aplanar.py                   Respuestas de las APIs a filas de las tablas raw
│   ├── staging.py                   Lectura y escritura de Parquet
│   ├── warehouse.py                 Conexión y carga a Redshift
│   ├── config_db.py                 Lectura de la base auxiliar
│   ├── pipeline.py                  Pasos que llama el DAG
│   ├── config.py                    Variables de entorno
│   └── utils.py                     Decorador de logging y sesión HTTP con reintentos
├── sql/00_raw_ddl.sql               Tablas de la capa raw
├── dbt/                             Transformación (T)
│   ├── models/staging/              Tipos y limpieza
│   ├── models/intermediate/         Reglas de negocio
│   ├── models/marts/                Dimensiones, hechos y marts
│   ├── snapshots/                   SCD2 de indicadores
│   ├── tests/                       Tests propios (genéricos y singulares)
│   ├── dbt_project.yml
│   └── profiles.yml                 Targets redshift y postgres
├── config_db/init.sql               Catálogo inicial de la base auxiliar
├── tests/                           Unitarios, DAG y de punta a punta
├── scripts/                         Preparar el entorno y probar las APIs
├── docker-compose.yaml              Airflow 3 + bases PostgreSQL
├── Dockerfile                       Imagen de Airflow con las dependencias y dbt
└── .github/workflows/ci.yaml        CI
```

## Limitaciones y próximos pasos

- **Alertas:** sumar un callback que avise por Slack o mail el resultado de cada corrida.
- **Carga con `COPY`:** mover el staging a S3 y cargar con `COPY` si el volumen crece.
- **Hechos incrementales:** pasar `fact_cotizacion_dolar` y `fact_indicador_diario` a materialización `incremental` cuando el volumen lo justifique.
- **Redshift:** definir `DISTKEY` y `SORTKEY` (por ejemplo, `SORTKEY(fecha)` en los hechos) con la configuración de dbt, y programar `VACUUM` en la capa raw por el borrado e inserción.
- **Frescura de las fuentes:** sumar `loaded_at_field` y `dbt source freshness` para alertar si una fuente deja de publicar.
- **Más indicadores del BCRA:** se pueden sumar la BADLAR (7), la base monetaria (15) o las bandas cambiarias (1187 y 1188) con un `INSERT` en la base auxiliar.
