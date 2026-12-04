Clase 1


OLTP --> Base de datos para transacciones muchas y chicas (batchs)

OLAP --> Base de datos analíticas 



Clase 2



**Data Warehouse**: Repositorio central con datos integrados, históricos y listos para analizar. 

Según Inmon:
	- Orientado a temas (área de negocio ej: ventas, clientes, logística) no por aplicación.

&#x09;- Integrado: combina fuentes de datos distintas.

&#x09;- Variante en el tiempo. Guarda la historia para comparar períodos y detectar tendencias.

&#x09;- No volátil. Los Datos se cargan y se consultan: no se modifican ni se borran. 



Con el tiempo se sumaron -> Fuente de verdad y metadatos que describen los datos



Se divide en **teoría** en 3 capas -> | Staging | Core | Marts | (Puede agregarse landing o la arquitectura medalion)

Cada capa tiene un propósito.



Normalización de datos --> vienen los datos NORMALIZADOS con las 3F 

Se desnormaliza en el modelado dimensional.  Repite datos pero simplifica y acelera consultas analíticas.



Tablas de Hechos 

Tablas de Dimensiones



Granuralidad --> nivel de detalle de una tabla de HECHOS



Tablas de Hechos 3 tipos. 



Matriz bus de Kimball



**SCD Slowly changing dimension** --> Dimensiones lentamente cambientes. 



&#x09;Tipo 0: No cambia. Atributos fijos.

&#x09;Tipo 1: Se sobreescribo.

&#x09;Tipo 2: Con historia. Se agrega una fila con fechas de vigencia. **Nueva fila**

&#x09;Tipo 3: Valor Previo, solo guardo el valor anterior en otra columna. Poco usado. 



















