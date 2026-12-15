-- Indicadores activos en la base auxiliar.
select
    trim(indicador_id)   as indicador_id,
    lower(trim(fuente))  as fuente,
    trim(codigo)         as codigo,
    nombre_corto
from {{ source('raw', 'raw_config_indicadores') }}
