# Atajos de uso. En Windows se pueden correr desde WSL o Git Bash, o copiar el comando de cada regla.
.PHONY: setup up down logs probar-apis test e2e dbt-build dbt-docs lint format typecheck check backfill

setup:  ## Crea .env, el secreto de Airflow y las carpetas
	python scripts/preparar_entorno.py

up:  ## Levanta Airflow y las bases
	docker compose up -d --build

down:  ## Apaga todo (los datos de las bases se conservan)
	docker compose down

logs:  ## Muestra los logs del scheduler
	docker compose logs -f airflow-scheduler

probar-apis:  ## Llama a las tres APIs con datos reales
	python scripts/probar_apis.py

test:  ## Tests unitarios
	pytest -m "not e2e" -v

e2e:  ## Tests de punta a punta contra un PostgreSQL temporal en Docker
	docker run --rm -d --name radar-e2e -p 5434:5432 -e POSTGRES_PASSWORD=postgres postgres:16
	until docker exec radar-e2e pg_isready -U postgres >/dev/null 2>&1; do sleep 1; done
	E2E_DB_HOST=localhost E2E_DB_PORT=5434 pytest -m e2e -v; status=$$?; docker stop radar-e2e; exit $$status

dbt-build:  ## Corre dbt build dentro del contenedor (sin volver a extraer)
	docker compose exec airflow-scheduler bash -c '"$$DBT_BIN" build --project-dir "$$DBT_PROJECT_DIR" --profiles-dir "$$DBT_PROJECT_DIR" --target-path /tmp/dbt/target --log-path /tmp/dbt/logs'

dbt-docs:  ## Genera la documentación de dbt (linaje de modelos) en dbt/target
	docker compose exec airflow-scheduler bash -c '"$$DBT_BIN" docs generate --project-dir "$$DBT_PROJECT_DIR" --profiles-dir "$$DBT_PROJECT_DIR" --target-path "$$DBT_PROJECT_DIR/target"'

lint:  ## Lint, formato y docstrings
	ruff check .
	ruff format --check .

format:  ## Formatea el código
	ruff format .
	ruff check --fix .

typecheck:  ## Chequeo de tipos
	mypy

check: lint typecheck test  ## Todo lo que corre CI

backfill:  ## Carga historia: make backfill DESDE=2025-01-01 HASTA=2025-12-31
	docker compose exec airflow-scheduler airflow backfill create --dag-id radar_financiero --from-date $(DESDE) --to-date $(HASTA)
