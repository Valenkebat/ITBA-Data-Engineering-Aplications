-- Casas de cambio activas. El booleano viaja como texto en la capa raw.
select
    lower(trim(casa))                                             as casa,
    nombre,
    descripcion,
    lower(trim(cotiza_todos_los_dias)) in ('true', 't', '1')      as cotiza_todos_los_dias
from {{ source('raw', 'raw_config_casas') }}
