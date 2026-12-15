-- Hechos de indicadores (BCRA y FRED). Grano: una fila por indicador y día.
-- Cada valor apunta a la versión de dim_indicador vigente en su fecha.
select
    v.fecha,
    d.indicador_sk,
    v.indicador_id,
    v.valor
from {{ ref('int_indicadores_valores') }} v
join {{ ref('dim_indicador') }} d
  on d.indicador_id = v.indicador_id
 and v.fecha >= d.valido_desde
 and v.fecha < d.valido_hasta
