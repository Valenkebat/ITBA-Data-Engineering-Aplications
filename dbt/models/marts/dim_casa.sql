-- Dimensión de casas de cambio (tipo 1: se reemplaza con el catálogo actual).
select casa, nombre, descripcion, cotiza_todos_los_dias
from {{ ref('stg_config__casas') }}
