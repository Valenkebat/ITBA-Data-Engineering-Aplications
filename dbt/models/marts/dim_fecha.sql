-- Dimensión fecha: todas las fechas con algún hecho, con sus atributos de calendario.
with fechas as (
    select fecha from {{ ref('int_cotizaciones_con_mercado') }}
    union
    select fecha from {{ ref('int_indicadores_valores') }}
),

feriados as (
    select fecha, nombre from {{ ref('stg_argentinadatos__feriados') }}
)

select
    f.fecha,
    cast(extract(year from f.fecha) as integer)    as anio,
    cast(extract(quarter from f.fecha) as integer) as trimestre,
    cast(extract(month from f.fecha) as integer)   as mes,
    cast(extract(day from f.fecha) as integer)     as dia,
    case cast(extract(dow from f.fecha) as integer)
        when 0 then 'domingo'
        when 1 then 'lunes'
        when 2 then 'martes'
        when 3 then 'miércoles'
        when 4 then 'jueves'
        when 5 then 'viernes'
        when 6 then 'sábado'
    end                                                                                   as nombre_dia,
    case when cast(extract(dow from f.fecha) as integer) in (0, 6) then true else false end as es_fin_de_semana,
    case when fe.fecha is not null then true else false end                                 as es_feriado,
    fe.nombre                                                                               as feriado
from fechas f
left join feriados fe
  on fe.fecha = f.fecha
