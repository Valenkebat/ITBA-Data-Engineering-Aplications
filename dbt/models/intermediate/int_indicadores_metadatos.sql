-- Descripción actual de cada indicador activo, con los mismos campos para las dos
-- fuentes. Es la entrada del snapshot (SCD2): nombre, unidad y frecuencia pueden
-- cambiar con el tiempo. Si la API no describe un indicador, se usa el nombre
-- corto de la base auxiliar.
with indicadores as (
    select * from {{ ref('stg_config__indicadores') }}
),

bcra as (
    select * from {{ ref('stg_bcra__catalogo') }}
),

fred as (
    select * from {{ ref('stg_fred__series') }}
)

select
    i.indicador_id,
    i.fuente,
    i.codigo,
    coalesce(b.nombre, f.nombre, i.nombre_corto) as nombre,
    coalesce(b.unidad, f.unidad)                 as unidad,
    coalesce(b.frecuencia, f.frecuencia)         as frecuencia
from indicadores i
left join bcra b
  on i.fuente = 'bcra' and b.codigo = i.codigo
left join fred f
  on i.fuente = 'fred' and f.codigo = i.codigo
