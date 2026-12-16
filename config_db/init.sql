-- Base PostgreSQL auxiliar: catálogo de lo que sigue el pipeline.
-- Se ejecuta una sola vez, cuando el contenedor crea la base por primera vez.
-- Para sumar o pausar un indicador alcanza con un INSERT o un UPDATE, sin tocar código.

CREATE SCHEMA IF NOT EXISTS catalogo;

-- cotiza_todos_los_dias: si es FALSE, dbt descarta los fines de semana y feriados de
-- esa casa (en int_cotizaciones_con_mercado), porque esos días la API repite el último
-- valor hábil. Python igual los extrae y los carga en raw, sin filtrar.
-- casa de dolar sería la fuente de la cotización, no el tipo de cambio en sí. Por ejemplo, "oficial" es la casa que publica el dólar oficial, 
-- y "blue" es la casa que publica el dólar blue.
CREATE TABLE catalogo.casas_dolar (
    casa                   VARCHAR(40)   PRIMARY KEY,
    nombre                 VARCHAR(100)  NOT NULL,
    descripcion            VARCHAR(300),
    cotiza_todos_los_dias  BOOLEAN       NOT NULL DEFAULT FALSE,
    activa                 BOOLEAN       NOT NULL DEFAULT TRUE
);

INSERT INTO catalogo.casas_dolar (casa, nombre, descripcion, cotiza_todos_los_dias) VALUES
    ('oficial',         'Dólar oficial',        'Promedio de venta minorista en bancos',                            FALSE),
    ('mayorista',       'Dólar mayorista',      'Mercado de cambios entre entidades',                               FALSE),
    ('blue',            'Dólar blue',           'Mercado informal',                                                 FALSE),
    ('bolsa',           'Dólar MEP',            'Compra de bonos en pesos y venta en dólares en el mercado local',  FALSE),
    ('contadoconliqui', 'Contado con liqui',    'Compra de activos en pesos y venta en dólares en el exterior',     FALSE),
    ('cripto',          'Dólar cripto',         'Stablecoins en exchanges',                                         TRUE);

CREATE TABLE catalogo.indicadores (
    indicador_id  VARCHAR(60)   PRIMARY KEY,
    fuente        VARCHAR(20)   NOT NULL CHECK (fuente IN ('bcra', 'fred')),
    codigo        VARCHAR(40)   NOT NULL,
    nombre_corto  VARCHAR(100)  NOT NULL,
    activo        BOOLEAN       NOT NULL DEFAULT TRUE,
    UNIQUE (fuente, codigo)
);

-- indicador_id = fuente + '_' + código de la serie en la API.
-- Los IDs del BCRA se consultan en el catálogo: GET /estadisticas/v4.0/monetarias
INSERT INTO catalogo.indicadores (indicador_id, fuente, codigo, nombre_corto) VALUES
    ('bcra_1',             'bcra', '1',            'Reservas internacionales'),
    ('bcra_4',             'bcra', '4',            'Tipo de cambio minorista'),
    ('bcra_5',             'bcra', '5',            'Tipo de cambio mayorista de referencia'),
    ('fred_DCOILWTICO',    'fred', 'DCOILWTICO',   'Petróleo WTI'),
    ('fred_DCOILBRENTEU',  'fred', 'DCOILBRENTEU', 'Petróleo Brent'),
    ('fred_DHHNGSP',       'fred', 'DHHNGSP',      'Gas natural Henry Hub'),
    ('fred_SP500',         'fred', 'SP500',        'Índice S&P 500');
