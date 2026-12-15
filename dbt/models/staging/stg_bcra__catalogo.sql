-- Catálogo de variables del BCRA con nombres del proyecto.
select
    trim(idvariable)   as codigo,
    descripcion        as nombre,
    unidadexpresion    as unidad,
    periodicidad       as frecuencia,
    categoria
from {{ source('raw', 'raw_bcra_catalogo') }}
