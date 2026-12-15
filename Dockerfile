# Imagen de Airflow con las dependencias del pipeline y dbt.
FROM apache/airflow:3.1.8-python3.12

COPY requirements.txt requirements-dbt.txt /tmp/

# Dependencias de la extracción y carga. Se reinstala la misma versión de Airflow
# para que pip no la actualice al resolver dependencias.
RUN pip install --no-cache-dir "apache-airflow==${AIRFLOW_VERSION}" -r /tmp/requirements.txt

# dbt en un entorno virtual aparte: sus dependencias chocan con las de Airflow.
RUN python -m venv /home/airflow/dbt-venv \
    && /home/airflow/dbt-venv/bin/pip install --no-cache-dir -r /tmp/requirements-dbt.txt
