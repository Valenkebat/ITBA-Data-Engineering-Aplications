-- Test genérico propio: falla si alguna combinación de columnas se repite.
-- Es la clave del grano de cada tabla (por ejemplo, casa + fecha).
{% test combinacion_unica(model, columnas) %}

select {{ columnas | join(', ') }}, count(*) as repeticiones
from {{ model }}
group by {{ columnas | join(', ') }}
having count(*) > 1

{% endtest %}
