-- Hechos de cotizaciones. Grano: una fila por casa de cambio y día con mercado.
select
    fecha,
    casa,
    compra,
    venta,
    spread_pct
from {{ ref('int_cotizaciones_con_mercado') }}
