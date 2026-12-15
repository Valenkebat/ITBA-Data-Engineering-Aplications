-- Test genérico propio: falla si algún valor de la columna cae fuera de [minimo, maximo].
-- Los nulos no se evalúan acá (para eso está not_null).
{% test entre(model, column_name, minimo, maximo) %}

select *
from {{ model }}
where {{ column_name }} < {{ minimo }}
   or {{ column_name }} > {{ maximo }}

{% endtest %}
