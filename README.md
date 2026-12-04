# ITBA – Data Engineering Applications

Material, apuntes y prácticas de la materia **Data Engineering Applications** del ITBA (2026).

## Contenido

```
.
├── Apuntes/                         # Slides, notas y ejercicios por clase
│   ├── 02/Notas.md                  # Notas propias (OLTP/OLAP, Data Warehouse, modelado)
│   ├── 05 practice_netflix_titles/  # Dataset para la práctica de procesamiento
│   └── 09 -pyspark-practica/clima/  # Pipeline medallion con PySpark
├── exploration/
│   └── explorer.ipynb               # Notebook para explorar APIs y sus endpoints
└── TP_DEA_2026.pptx                 # Consigna del trabajo práctico
```

### Clases

| # | Tema | Material |
|---|------|----------|
| 01 | Intro a Data Engineering | `Apuntes/01 - Intro a Data Engineering.pptx` |
| 02 | Data Warehouse, modelado dimensional y pipelines | `.pptx` + [notas](Apuntes/02/Notas.md) |
| 03 | Python para Data Engineering | `.pdf` |
| 04 | Git, Testing & CI/CD | `.pdf` |
| 05 | Procesamiento de datos | `.pptx` + ejercicios + dataset de Netflix |
| 06 | Docker para Data Applications | `.pdf` |
| 07 | Orquestación con Apache Airflow | `.pdf` |
| 08 | Transformación con dbt | `.pdf` |
| 09 | Distributed Processing & Apache Spark | `.pdf` + práctica `clima` |

## Práctica destacada: `clima`

Pipeline de clima horario de ciudades argentinas usando la API de [Open-Meteo](https://open-meteo.com/),
procesado con **PySpark** en arquitectura medallion (bronze → silver → gold). Incluye tests
con pytest, Docker y un workflow de CI/CD con GitHub Actions.

```bash
cd "Apuntes/09 -pyspark-practica/clima"
uv sync
uv run clima && uv run clima-bronze && uv run clima-silver && uv run clima-gold
```

Requisitos: Python 3.14, [uv](https://docs.astral.sh/uv/) y Java 17 o 21.
Más detalle en su [README](Apuntes/09%20-pyspark-practica/clima/README.md).

## Entorno de exploración

El notebook de `exploration/` usa un entorno virtual local (no está versionado):

```bash
cd exploration
python -m venv venv
venv\Scripts\activate        # Windows
pip install jupyter
```
