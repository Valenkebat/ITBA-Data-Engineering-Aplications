-- Test propio: cada valor de indicador tiene que llegar a la tabla de hechos.
-- Si un indicador no tuviera versión vigente en dim_indicador para su fecha,
-- el JOIN de fact_indicador_diario lo descartaría sin avisar.
select v.indicador_id, v.fecha
from {{ ref('int_indicadores_valores') }} v
left join {{ ref('fact_indicador_diario') }} f
  on f.indicador_id = v.indicador_id
 and f.fecha = v.fecha
where f.indicador_id is null
