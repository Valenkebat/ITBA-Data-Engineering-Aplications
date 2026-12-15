-- Cotizaciones con tipos. Una fila por casa y día: si una combinación se cargó
-- más de una vez, queda la carga más reciente.
with origen as (
    select * from {{ source('raw', 'raw_argentinadatos_cotizaciones') }}
),

tipado as (
    select
        lower(trim(casa))                  as casa,
        cast(left(fecha, 10) as date)      as fecha,
        cast(compra as double precision)   as compra,
        cast(venta as double precision)    as venta,
        _cargado_en                        as cargado_en
    from origen
),

numerado as (
    select
        *,
        row_number() over (partition by casa, fecha order by cargado_en desc) as nro_carga
    from tipado
)

select casa, fecha, compra, venta, cargado_en
from numerado
where nro_carga = 1
