-- Feriados nacionales: una fila por fecha (si hay dos feriados el mismo día, se unen los nombres).
select
    cast(left(fecha, 10) as date) as fecha,
    min(tipo)                     as tipo,
    min(nombre)                   as nombre
from {{ source('raw', 'raw_argentinadatos_feriados') }}
group by 1
