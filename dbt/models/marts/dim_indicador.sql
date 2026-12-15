-- Dimensión SCD2 de indicadores, a partir del historial del snapshot.
--
-- Cada versión vale en [valido_desde, valido_hasta). La primera versión de cada
-- indicador vale desde 1900-01-01: los metadatos se observan hoy, pero un backfill
-- carga valores de fechas anteriores, y esos valores también necesitan una versión.
with versiones as (
    select
        dbt_scd_id as indicador_sk,
        indicador_id,
        fuente,
        codigo,
        nombre,
        unidad,
        frecuencia,
        dbt_valid_from,
        dbt_valid_to,
        row_number() over (partition by indicador_id order by dbt_valid_from) as nro_version
    from {{ ref('snap_indicadores') }}
)

select
    indicador_sk,
    indicador_id,
    fuente,
    codigo,
    nombre,
    unidad,
    frecuencia,
    case when nro_version = 1 then cast('1900-01-01' as date) else cast(dbt_valid_from as date) end as valido_desde,
    coalesce(cast(dbt_valid_to as date), cast('9999-12-31' as date))                              as valido_hasta,
    case when dbt_valid_to is null then true else false end                                         as es_actual
from versiones
