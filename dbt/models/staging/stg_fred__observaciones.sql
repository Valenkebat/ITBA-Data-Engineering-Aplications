-- Observaciones de FRED con tipos. FRED marca con "." los días sin dato
-- (por ejemplo, feriados en Estados Unidos): esas filas se descartan.
with con_dato as (
    select
        'fred_' || trim(series_id)                    as indicador_id,
        cast(left(observation_date, 10) as date)      as fecha,
        cast(observation_value as double precision)   as valor,
        _cargado_en                                   as cargado_en
    from {{ source('raw', 'raw_fred_observaciones') }}
    where observation_value <> '.'
),

numerado as (
    select
        *,
        row_number() over (partition by indicador_id, fecha order by cargado_en desc) as nro_carga
    from con_dato
)

select indicador_id, fecha, valor
from numerado
where nro_carga = 1
