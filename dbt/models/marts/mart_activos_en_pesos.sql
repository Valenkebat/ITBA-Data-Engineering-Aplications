-- Data mart: precio de los activos cotizados en dólares (petróleo, gas) convertido a
-- pesos con el dólar oficial y con el CCL del mismo día. Excluye índices como el S&P 500.
--
-- Usa la versión actual de dim_indicador para describir y filtrar cada serie: el mart
-- muestra cada serie como se describe hoy ("as-is"). La versión vigente en la fecha
-- de cada valor ("as-was") sigue disponible en fact_indicador_diario.indicador_sk.
with dolar as (
    select
        fecha,
        max(case when casa = 'oficial' then venta end)         as oficial_venta,
        max(case when casa = 'contadoconliqui' then venta end) as ccl_venta
    from {{ ref('fact_cotizacion_dolar') }}
    group by fecha
)

select
    i.fecha,
    d.indicador_id,
    d.nombre,
    d.unidad,
    i.valor                      as valor_usd,
    dolar.oficial_venta,
    dolar.ccl_venta,
    i.valor * dolar.oficial_venta as valor_ars_oficial,
    i.valor * dolar.ccl_venta     as valor_ars_ccl
from {{ ref('fact_indicador_diario') }} i
join {{ ref('dim_indicador') }} d
  on d.indicador_id = i.indicador_id
 and d.es_actual
join dolar
  on dolar.fecha = i.fecha
where d.fuente = 'fred'
  and lower(d.unidad) like '%dollar%'
