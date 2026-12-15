-- Data mart: brecha cambiaria diaria entre el dólar oficial y los alternativos.
-- La CTE no se llama "pivot": en Redshift es palabra reservada.
-- Una fila por día, con el valor de venta de cada casa en columnas.
with ventas_por_casa as (
    select
        fecha,
        max(case when casa = 'oficial' then venta end)         as oficial_venta,
        max(case when casa = 'blue' then venta end)            as blue_venta,
        max(case when casa = 'bolsa' then venta end)           as mep_venta,
        max(case when casa = 'contadoconliqui' then venta end) as ccl_venta,
        max(case when casa = 'cripto' then venta end)          as cripto_venta
    from {{ ref('fact_cotizacion_dolar') }}
    group by fecha
)

select
    fecha,
    oficial_venta,
    blue_venta,
    mep_venta,
    ccl_venta,
    cripto_venta,
    (blue_venta / nullif(oficial_venta, 0) - 1) * 100 as brecha_blue_pct,
    (mep_venta / nullif(oficial_venta, 0) - 1) * 100  as brecha_mep_pct,
    (ccl_venta / nullif(oficial_venta, 0) - 1) * 100  as brecha_ccl_pct
from ventas_por_casa
