# [Nombre del proyecto]

> 🚧 **En construcción.** Ahora estoy explorando APIs en `exploration/` para elegir el tema.

Data Application de punta a punta. Un pipeline diario **extrae** datos de una API temporal,
los deja en **staging en Parquet**, los **carga** en un data warehouse (Redshift) y los
**modela** con SQL o dbt. Todo se orquesta con **Airflow**, se levanta con **Docker Compose** y
se testea en **CI con GitHub Actions**.

**Video de defensa:** _[link pendiente]_

---

## Fuente de datos

| | |
|---|---|
| **API** | _[pendiente]_ |
| **Qué mide** | _[pendiente]_ |
| **Por qué es temporal** | _[cada corrida trae datos nuevos o un estado distinto, con fecha y hora]_ |
| **Autenticación** | _[API key / sin registro]_ |
| **Límites** | _[rate limit, ventana histórica disponible]_ |

## Arquitectura

```
 API ──▶ Extracción (Python) ──▶ Staging (Parquet) ──▶ Raw (DW) ──▶ Modelo (SQL/dbt) ──▶ Marts
                 └──────────────────── Airflow: DAG diario, incremental e idempotente ────────────────────┘
                                  Docker Compose · GitHub Actions · tests
```

| Etapa | Herramienta | Detalle |
|---|---|---|
| Extracción | Python + `requests` / pandas o polars | Cada corrida pide solo su ventana (`data_interval_start` → `data_interval_end`) |
| Staging | Parquet | _[volumen local / S3]_ |
| Carga | Redshift | Capa raw |
| Transformación | _[SQL / dbt]_ | _[capas y modelos]_ |
| Orquestación | Airflow 3 | Reintentos, logs, backfill |

## Cómo correrlo

### Requisitos
- Docker y Docker Compose
- Credenciales de la API y del warehouse

### Pasos

```bash
git clone https://github.com/Valenkebat/ITBA-Data-Engineering-Aplications.git
cd ITBA-Data-Engineering-Aplications

cp .env.example .env        # completar con las credenciales
docker compose up -d        # levanta Airflow y todo lo necesario
```

Airflow queda en http://localhost:8080. Ahí activá el DAG `[nombre_del_dag]`.

### Tests

```bash
pytest
```

## Estructura del repo

```
.
├── dags/                # DAG de Airflow                       (pendiente)
├── src/                 # Extracción, transformación y carga   (pendiente)
├── tests/               # Tests unitarios                      (pendiente)
├── exploration/         # Notebooks para explorar APIs
├── .github/workflows/   # CI                                   (pendiente)
├── docker-compose.yml   #                                      (pendiente)
├── .env.example         #                                      (pendiente)
└── README.md
```

_[Actualizar con qué hace cada archivo a medida que se agregan.]_

## Modelo de datos

_[Diagrama y descripción de las tablas: hechos, dimensiones, granularidad, capas.]_

## Decisiones de diseño

- **Incrementalidad:** _[cómo se usa `data_interval` para pedir solo la ventana de cada corrida]_
- **Idempotencia:** _[cómo se evita duplicar si el DAG corre dos veces el mismo día: delete+insert, MERGE, claves únicas…]_
- **Transformaciones:** _[qué se hace en pandas/polars y qué en el DW, y por qué]_
- **Herramientas:** _[cualquier desvío de la arquitectura de referencia, justificado]_

## Checklist

### Mínimos

- [ ] README: cómo correrlo, qué hace cada archivo y decisiones de diseño
- [ ] `.env.example` sin credenciales reales
- [ ] 2 o más tests unitarios sobre transformaciones
- [ ] CI con GitHub Actions corriendo los tests en cada PR
- [ ] 1 o más PR mergeados, con descripción y tests en verde
- [ ] `docker compose up` levanta Airflow y todo lo necesario
- [ ] DAG que orquesta extracción, carga y transformación
- [ ] Extracción incremental con `data_interval`
- [ ] Idempotencia: correr dos veces no duplica
- [ ] Varias transformaciones en pandas/polars y/o SQL
- [ ] Staging en Parquet y resultado final en Redshift
- [ ] Video de defensa (10–12 min) con el link en este README

### Extras (mínimo 10 puntos, 5 de ellos de Modelado y datos)

| Bloque | Extra | Puntos | Estado |
|---|---|:-:|:-:|
| Modelado y datos | _[ej: Esquema estrella]_ | +3 | ⬜ |
| Modelado y datos | _[ej: ELT en capas]_ | +3 | ⬜ |
| Calidad y operación | _[ej: dbt]_ | +5 | ⬜ |
| Ingeniería de software | _[ej: Linting en CI]_ | +1 | ⬜ |
| | **Total** | **0** | |

_Cada extra suma solo si funciona, está completo y está explicado acá._
