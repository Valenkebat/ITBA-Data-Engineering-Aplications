-- Valores de BCRA y FRED en una sola tabla: tienen el mismo grano (indicador y día).
-- Solo los indicadores activos en la base auxiliar.
with valores as (
    select indicador_id, fecha, valor from {{ ref('stg_bcra__valores') }}
    union all
    select indicador_id, fecha, valor from {{ ref('stg_fred__observaciones') }}
)

select
    v.fecha,
    v.indicador_id,
    i.fuente,
    v.valor
from valores v
join {{ ref('stg_config__indicadores') }} i
  on i.indicador_id = v.indicador_id
