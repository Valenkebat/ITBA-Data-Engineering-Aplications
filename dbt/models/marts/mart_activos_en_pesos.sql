-- Data mart: precio de los activos cotizados en dólares (petróleo, gas) convertido a
-- pesos con el dólar oficial y con el CCL. Excluye índices como el S&P 500.
--
-- Tipo de cambio: el del último día con mercado cambiario argentino hasta la fecha del
-- valor (como mucho 7 días antes). Así, un feriado argentino en el que sí operó el
-- mercado de EE. UU. usa el cierre del día hábil anterior en vez de quedar vacío.
-- La columna fecha_dolar dice qué día de cambio se usó.
--
-- Usa la versión actual de dim_indicador para describir y filtrar cada serie: el mart
-- muestra cada serie como se describe hoy ("as-is"). La versión vigente en la fecha
-- de cada valor ("as-was") sigue disponible en fact_indicador_diario.indicador_sk.
with dolar as (
    -- Solo días con mercado: los fines de semana y feriados solo hay fila de cripto.
    select
        fecha,
        max(case when casa = 'oficial' then venta end)         as oficial_venta,
        max(case when casa = 'contadoconliqui' then venta end) as ccl_venta
    from {{ ref('fact_cotizacion_dolar') }}
    group by fecha
    having max(case when casa = 'oficial' then venta end) is not null
),

activos as (
    select
        i.fecha,
        d.indicador_id,
        d.nombre,
        d.unidad,
        i.valor
    from {{ ref('fact_indicador_diario') }} i
    join {{ ref('dim_indicador') }} d
      on d.indicador_id = i.indicador_id
     and d.es_actual
    where d.fuente = 'fred'
      and lower(d.unidad) like '%dollar%'
),

cruce as (
    -- Cada valor con los días de cambio de la semana previa; el más reciente gana.
    -- Left join: si no hay cambio en esa semana, el valor queda con los pesos vacíos.
    select
        a.*,
        dolar.fecha as fecha_dolar,
        dolar.oficial_venta,
        dolar.ccl_venta,
        row_number() over (
            partition by a.indicador_id, a.fecha
            order by dolar.fecha desc
        ) as orden
    from activos a
    left join dolar
      on dolar.fecha <= a.fecha
     and dolar.fecha > {{ dbt.dateadd('day', -7, 'a.fecha') }}
)

select
    fecha,
    indicador_id,
    nombre,
    unidad,
    valor                 as valor_usd,
    fecha_dolar,
    oficial_venta,
    ccl_venta,
    valor * oficial_venta as valor_ars_oficial,
    valor * ccl_venta     as valor_ars_ccl
from cruce
where orden = 1
