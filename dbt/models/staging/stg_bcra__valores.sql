-- Valores del BCRA con tipos y con el identificador de indicador del proyecto.
with tipado as (
    select
        'bcra_' || trim(idvariable)       as indicador_id,
        cast(left(fecha, 10) as date)     as fecha,
        cast(valor as double precision)   as valor,
        _cargado_en                       as cargado_en
    from {{ source('raw', 'raw_bcra_valores') }}
),

numerado as (
    select
        *,
        row_number() over (partition by indicador_id, fecha order by cargado_en desc) as nro_carga
    from tipado
)

select indicador_id, fecha, valor
from numerado
where nro_carga = 1
