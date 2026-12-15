-- Test propio: el dólar de ArgentinaDatos no puede diferir más del umbral de la
-- misma serie publicada por el BCRA. Compara el oficial con el minorista (ID 4)
-- y el mayorista con el mayorista de referencia (ID 5), en los días con dato en
-- ambas fuentes. No coinciden al centavo (el BCRA publica con 4 decimales y
-- ArgentinaDatos con 1); una diferencia mayor al umbral indica un dato equivocado.
with pares as (
    select 'oficial' as casa, 'bcra_4' as indicador_id
    union all
    select 'mayorista', 'bcra_5'
)

select
    c.fecha,
    c.casa,
    c.venta,
    v.valor as valor_bcra,
    abs(c.venta / v.valor - 1) * 100 as diferencia_pct
from {{ ref('fact_cotizacion_dolar') }} c
join pares p
  on p.casa = c.casa
join {{ ref('int_indicadores_valores') }} v
  on v.indicador_id = p.indicador_id
 and v.fecha = c.fecha
where abs(c.venta / v.valor - 1) * 100 > {{ var('umbral_consistencia_pct') }}
