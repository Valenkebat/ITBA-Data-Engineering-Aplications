-- Capa raw: los datos tal como llegan de cada fuente, aplanados a una fila por
-- registro y guardados como texto. No hay tipos, filtros ni reglas de negocio:
-- todo eso lo hace dbt (la T de ELT).
--
-- Python crea estas tablas si no existen y en cada corrida reemplaza solo la
-- ventana que extrajo. Las columnas `_cargado_en` registran cuándo se cargó cada fila.
-- Compatible con Redshift y con PostgreSQL (se usa PostgreSQL en los tests).

-- ArgentinaDatos: GET /v1/cotizaciones/dolares/{casa}/{YYYY/MM/DD}
CREATE TABLE IF NOT EXISTS __SCHEMA__.raw_argentinadatos_cotizaciones (
    casa         VARCHAR(64),
    compra       VARCHAR(64),
    venta        VARCHAR(64),
    fecha        VARCHAR(64),
    _cargado_en  TIMESTAMP NOT NULL
);

-- ArgentinaDatos: GET /v1/feriados/{año}
CREATE TABLE IF NOT EXISTS __SCHEMA__.raw_argentinadatos_feriados (
    fecha        VARCHAR(64),
    tipo         VARCHAR(64),
    nombre       VARCHAR(500),
    _cargado_en  TIMESTAMP NOT NULL
);

-- BCRA: GET /estadisticas/v4.0/monetarias/{idVariable} (results[].detalle[] aplanado)
CREATE TABLE IF NOT EXISTS __SCHEMA__.raw_bcra_valores (
    idvariable   VARCHAR(16),
    fecha        VARCHAR(64),
    valor        VARCHAR(64),
    _cargado_en  TIMESTAMP NOT NULL
);

-- BCRA: GET /estadisticas/v4.0/monetarias (catálogo completo)
CREATE TABLE IF NOT EXISTS __SCHEMA__.raw_bcra_catalogo (
    idvariable            VARCHAR(16),
    descripcion           VARCHAR(1000),
    categoria             VARCHAR(500),
    tiposerie             VARCHAR(200),
    periodicidad          VARCHAR(16),
    unidadexpresion       VARCHAR(500),
    moneda                VARCHAR(16),
    primerfechainformada  VARCHAR(64),
    ultfechainformada     VARCHAR(64),
    ultvalorinformado     VARCHAR(64),
    _cargado_en           TIMESTAMP NOT NULL
);

-- FRED: GET /fred/series/observations
-- `date` y `value` se renombran porque son palabras reservadas en SQL.
CREATE TABLE IF NOT EXISTS __SCHEMA__.raw_fred_observaciones (
    series_id          VARCHAR(64),
    observation_date   VARCHAR(64),
    observation_value  VARCHAR(64),
    realtime_start     VARCHAR(64),
    realtime_end       VARCHAR(64),
    _cargado_en        TIMESTAMP NOT NULL
);

-- FRED: GET /fred/series
CREATE TABLE IF NOT EXISTS __SCHEMA__.raw_fred_series (
    id                   VARCHAR(64),
    title                VARCHAR(500),
    units                VARCHAR(200),
    frequency            VARCHAR(64),
    seasonal_adjustment  VARCHAR(200),
    observation_start    VARCHAR(64),
    observation_end      VARCHAR(64),
    last_updated         VARCHAR(64),
    _cargado_en          TIMESTAMP NOT NULL
);

-- Base auxiliar (PostgreSQL): copia del catálogo que siguió esta corrida.
CREATE TABLE IF NOT EXISTS __SCHEMA__.raw_config_casas (
    casa                   VARCHAR(64),
    nombre                 VARCHAR(200),
    descripcion            VARCHAR(500),
    cotiza_todos_los_dias  VARCHAR(16),
    _cargado_en            TIMESTAMP NOT NULL
);

CREATE TABLE IF NOT EXISTS __SCHEMA__.raw_config_indicadores (
    indicador_id  VARCHAR(64),
    fuente        VARCHAR(16),
    codigo        VARCHAR(64),
    nombre_corto  VARCHAR(200),
    _cargado_en   TIMESTAMP NOT NULL
);
