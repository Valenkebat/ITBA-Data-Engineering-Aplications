-- Cotizaciones de los días en que cada casa realmente cotiza.
--
-- Los fines de semana y feriados ArgentinaDatos repite el último valor hábil
-- (en la historia, el sábado repite al viernes en el 96-98 % de los casos y el
-- domingo en el 100 %). Esos días se descartan, salvo para las casas marcadas
-- en la base auxiliar como `cotiza_todos_los_dias` (el dólar cripto).
-- También se descartan las casas que no están activas en el catálogo.
with cotizaciones as (
    select * from {{ ref('stg_argentinadatos__cotizaciones') }}
),

casas as (
    select casa, cotiza_todos_los_dias from {{ ref('stg_config__casas') }}
),

feriados as (
    select fecha from {{ ref('stg_argentinadatos__feriados') }}
)

select
    c.fecha,
    c.casa,
    c.compra,
    c.venta,
    (c.venta / nullif(c.compra, 0) - 1) * 100 as spread_pct
from cotizaciones c
join casas k
  on k.casa = c.casa
left join feriados f
  on f.fecha = c.fecha
where k.cotiza_todos_los_dias
   or (extract(dow from c.fecha) not in (0, 6) and f.fecha is null)
