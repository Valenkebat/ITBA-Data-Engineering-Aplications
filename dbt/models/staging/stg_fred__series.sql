-- Metadatos de las series de FRED con nombres del proyecto.
select
    trim(id)    as codigo,
    title       as nombre,
    units       as unidad,
    frequency   as frecuencia
from {{ source('raw', 'raw_fred_series') }}
