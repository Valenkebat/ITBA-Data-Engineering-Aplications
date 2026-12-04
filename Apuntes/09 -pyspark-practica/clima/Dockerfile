# Imagen oficial de uv con Python 3.14, más Java 21 para PySpark.
FROM ghcr.io/astral-sh/uv:python3.14-trixie-slim

RUN apt-get update \
    && apt-get install -y --no-install-recommends openjdk-21-jre-headless procps \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY . .
# El cache de uv evita volver a descargar PySpark cada vez que cambia el código.
RUN --mount=type=cache,target=/root/.cache/uv uv sync --frozen --no-dev

ENV PATH="/app/.venv/bin:$PATH"

# Por defecto corre el pipeline completo, en orden.
CMD ["sh", "-c", "clima && clima-bronze && clima-silver && clima-gold"]
