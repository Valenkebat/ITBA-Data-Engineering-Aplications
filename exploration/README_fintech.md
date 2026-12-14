# Exploración de APIs financieras: dólar, BCRA y FRED

Documentación de las tres APIs candidatas para el pipeline: endpoints, parámetros, formato de las respuestas y esquema de los datos ya limpios. Acompaña a la notebook [`explorer_fintech.ipynb`](explorer_fintech.ipynb).

Los puntos marcados con **(a confirmar)** salen de la documentación oficial y se verifican con datos reales en la sección indicada de la notebook.

## Índice

- [Fuentes de datos](#fuentes-de-datos)
- [ArgentinaDatos: cotizaciones del dólar](#argentinadatos-cotizaciones-del-dólar)
- [BCRA: Estadísticas Monetarias v4.0](#bcra-estadísticas-monetarias-v40)
- [FRED: petróleo, gas y S&P 500](#fred-petróleo-gas-y-sp-500)
- [Esquema de los datos limpios](#esquema-de-los-datos-limpios)
- [Frescura de los datos](#frescura-de-los-datos)
- [Convenciones](#convenciones)
- [Cómo correr la exploración](#cómo-correr-la-exploración)
- [Referencias](#referencias)

## Fuentes de datos

| Fuente | Qué aporta | Autenticación | Filtro temporal | Formato |
|---|---|---|---|---|
| ArgentinaDatos | Compra y venta del dólar oficial, mayorista, blue, MEP, CCL y cripto | Sin autenticación | Fecha en el path | JSON |
| BCRA, Estadísticas Monetarias v4.0 | Reservas, tipo de cambio de referencia, tasas y otras variables | Sin autenticación | `desde` / `hasta` | JSON |
| FRED (Federal Reserve Bank of St. Louis) | Petróleo WTI y Brent, gas Henry Hub, S&P 500 | API key gratuita | `observation_start` / `observation_end` | JSON |

Las tres aceptan una ventana de fechas, así que permiten extracción incremental (cada corrida pide solo su día) y backfill de períodos pasados.

## ArgentinaDatos: cotizaciones del dólar

API abierta con cotizaciones históricas del dólar en Argentina, que toma los datos de DolarApi.

- **URL base:** `https://api.argentinadatos.com/v1/cotizaciones/dolares`
- **Autenticación:** no requiere.
- **Límite de uso:** no está documentado. El pipeline espacia los pedidos y reintenta los errores 429.

### Casas disponibles

| `casa` | Qué es |
|---|---|
| `oficial` | Promedio de venta minorista en bancos |
| `mayorista` | Mercado de cambios entre entidades |
| `blue` | Mercado informal |
| `bolsa` | Dólar MEP: compra de bonos en pesos y venta en dólares en el mercado local |
| `contadoconliqui` | CCL: compra de activos en pesos y venta en dólares en el exterior |
| `cripto` | Stablecoins en exchanges |
| `solidario`, `turista` | Oficial con impuestos (no se usan) |

### Endpoint 1: historia completa de una casa

```
GET /{casa}
```

Devuelve todas las cotizaciones de la casa. Se usa solo para explorar: una llamada por casa muestra toda la historia y en qué días hay datos.

### Endpoint 2: cotización de una casa en una fecha

Es el que usa el pipeline, porque pide solo la ventana de la corrida.

```
GET /{casa}/{YYYY}/{MM}/{DD}
```

| Parámetro | Ejemplo | Descripción |
|---|---|---|
| `casa` | `blue` | Casa de cambio (ver tabla) |
| `YYYY/MM/DD` | `2025/12/10` | Fecha, con barras |

Ejemplo:

```
GET https://api.argentinadatos.com/v1/cotizaciones/dolares/blue/2025/12/10
```

**Respuesta:**

```json
{ "casa": "blue", "compra": 1420.0, "venta": 1440.0, "fecha": "2025-12-10" }
```

| Campo | Tipo | Descripción |
|---|---|---|
| `casa` | string | Casa de cambio |
| `compra` | float | Precio de compra, en pesos |
| `venta` | float | Precio de venta, en pesos |
| `fecha` | date (`YYYY-MM-DD`) | Día de la cotización |
| `moneda` | string | `USD`. Aparece en el endpoint de todas las casas; **(a confirmar)** si viene en estos |

**Particularidades:**

- **Días sin cotización (a confirmar, notebook 2.3):** el pipeline asume que un fin de semana o feriado responde 404. Si en cambio devuelve el último día hábil, hay que filtrar por la `fecha` de la respuesta y no por la pedida.
- **Fines de semana por casa (a confirmar, notebook 2.2):** el dólar cripto puede cotizar todos los días; el resto, solo los hábiles.
- Una llamada trae una sola casa y una sola fecha: una corrida diaria de 6 casas son 6 llamadas.
- La clave de una cotización es `casa + fecha`.

## BCRA: Estadísticas Monetarias v4.0

API oficial del Banco Central con las series que publica, incluidas las "principales variables". La versión 3.0 tiene fecha de deprecación el 28/02/2026.

- **URL base:** `https://api.bcra.gob.ar/estadisticas/v4.0/monetarias`. El manual de la v4 la escribe en minúscula; las versiones anteriores usaban `Monetarias` **(a confirmar, notebook 3.1)**.
- **Autenticación:** no requiere. El tráfico se controla por IP.
- **Certificados:** la API tuvo problemas con su cadena de certificados SSL. Si aparece un error de certificado, no se desactiva la verificación: se pasa a `requests` un bundle con la cadena completa (`verify="ruta/al/bundle.pem"`).

### Endpoint 1: catálogo de variables

```
GET /monetarias
```

| Parámetro | Descripción |
|---|---|
| `idVariable` | Filtra una variable |
| `categoria`, `tipoSerie` | Filtran por categoría o tipo |
| `periodicidad` | `D` (diaria), `M` (mensual), `T` (trimestral), `Q` |
| `unidadExpresion` | Acepta texto parcial |
| `offset`, `limit` | Paginación. `limit` por defecto: 1000 |

**Respuesta:**

```json
{
  "status": 200,
  "metadata": { "resultset": { "count": 1, "offset": 0, "limit": 1000 } },
  "results": [
    {
      "idVariable": 1,
      "descripcion": "Reservas Internacionales del BCRA (en millones de dólares)",
      "categoria": "Principales Variables",
      "tipoSerie": "Saldos",
      "periodicidad": "D",
      "unidadExpresion": "En millones de USD",
      "moneda": "ME",
      "primerFechaInformada": "1996-01-02",
      "ultFechaInformada": "2025-12-11",
      "ultValorInformado": 42010.0
    }
  ]
}
```

| Campo | Tipo | Descripción |
|---|---|---|
| `idVariable` | int | Identificador de la variable |
| `descripcion` | string | Nombre de la variable |
| `categoria` | string | Por ejemplo, `Principales Variables` |
| `tipoSerie` | string | Por ejemplo, `Saldos`, `Tasa` |
| `periodicidad` | string | `D`, `M`, `T` o `Q` |
| `unidadExpresion` | string | Unidad de los valores |
| `moneda` | string | `ME` (moneda extranjera) o `MN` (moneda nacional) |
| `primerFechaInformada` | date | Primer dato de la serie |
| `ultFechaInformada` | date | Último dato publicado |
| `ultValorInformado` | float | Valor del último dato |

### Endpoint 2: valores de una variable

```
GET /monetarias/{idVariable}
```

| Parámetro | Ejemplo | Descripción |
|---|---|---|
| `desde` | `2025-12-01` | Inicio de la ventana (ISO 8601) |
| `hasta` | `2025-12-11` | Fin de la ventana (ISO 8601) |
| `offset` | `0` | Registros a saltear |
| `limit` | `3000` | Registros a devolver. Por defecto 1000, máximo 3000 |

Ejemplo:

```
GET https://api.bcra.gob.ar/estadisticas/v4.0/monetarias/1?desde=2025-12-01&hasta=2025-12-11
```

**Respuesta:** los valores vienen anidados en `results[].detalle[]`.

```json
{
  "status": 200,
  "metadata": { "resultset": { "count": 2, "offset": 0, "limit": 1000 } },
  "results": [
    {
      "idVariable": 1,
      "detalle": [
        { "fecha": "2025-12-11", "valor": 42010.0 },
        { "fecha": "2025-12-10", "valor": 41950.0 }
      ]
    }
  ]
}
```

| Campo | Tipo | Descripción |
|---|---|---|
| `results[].idVariable` | int | Variable consultada |
| `results[].detalle[].fecha` | date (`YYYY-MM-DD`) | Día del valor |
| `results[].detalle[].valor` | float | Valor, en la unidad de la variable |

**Particularidades:**

- **IDs:** el manual solo documenta el 1 (reservas internacionales). El resto se busca en el catálogo (notebook 3.2).
- **Paginación (a confirmar, notebook 3.4):** si `metadata.resultset.count` es el total de registros, compararlo con lo devuelto dice si hace falta paginar. Una corrida diaria trae pocos registros, así que no debería hacer falta.
- **Orden (a confirmar, notebook 3.3):** `detalle` puede venir del más nuevo al más viejo; el pipeline ordena por fecha.
- La clave de un valor es `idVariable + fecha`.

## FRED: petróleo, gas y S&P 500

Base de datos económica de la Reserva Federal de St. Louis.

- **URL base:** `https://api.stlouisfed.org/fred`
- **Autenticación:** API key gratuita, en el parámetro `api_key`. Se pide en https://fredaccount.stlouisfed.org/apikeys.
- **Formato:** hay que pedir `file_type=json`; por defecto responde XML.
- **Cuidado con la key:** va en la URL, así que cualquier log o mensaje de error que incluya la URL la expone.

### Series usadas

| ID | Qué es | Unidad (a confirmar, notebook 4.1) |
|---|---|---|
| `DCOILWTICO` | Petróleo WTI, Cushing, Oklahoma | Dólares por barril |
| `DCOILBRENTEU` | Petróleo Brent, Europa | Dólares por barril |
| `DHHNGSP` | Gas natural, Henry Hub | Dólares por millón de BTU |
| `SP500` | Índice S&P 500 | Índice |

### Endpoint 1: metadatos de una serie

```
GET /series?series_id={ID}&api_key={KEY}&file_type=json
```

**Respuesta:**

```json
{
  "seriess": [
    {
      "id": "DCOILWTICO",
      "title": "Crude Oil Prices: West Texas Intermediate (WTI) - Cushing, Oklahoma",
      "observation_start": "1986-01-02",
      "observation_end": "2025-12-08",
      "frequency": "Daily",
      "units": "Dollars per Barrel",
      "seasonal_adjustment": "Not Seasonally Adjusted",
      "last_updated": "2025-12-10 15:32:01-06",
      "notes": "..."
    }
  ]
}
```

| Campo | Descripción |
|---|---|
| `id` | ID de la serie |
| `title` | Nombre |
| `units` | Unidad de los valores |
| `frequency` | Frecuencia |
| `observation_start` / `observation_end` | Primer y último dato disponible |
| `last_updated` | Última actualización de la serie |
| `notes` | Fuente original y aclaraciones |

`title`, `units` y `frequency` describen la serie y pueden cambiar con el tiempo: son candidatos a una dimensión SCD2.

### Endpoint 2: observaciones

```
GET /series/observations
```

| Parámetro | Ejemplo | Descripción |
|---|---|---|
| `series_id` | `DCOILWTICO` | Serie |
| `api_key` | | Key de 32 caracteres |
| `file_type` | `json` | Formato de la respuesta |
| `observation_start` | `2025-12-08` | Inicio de la ventana |
| `observation_end` | `2025-12-12` | Fin de la ventana |

**Respuesta:**

```json
{
  "observation_start": "2025-12-08",
  "observation_end": "2025-12-12",
  "units": "lin",
  "count": 3,
  "observations": [
    { "realtime_start": "2025-12-12", "realtime_end": "2025-12-12", "date": "2025-12-10", "value": "58.25" },
    { "realtime_start": "2025-12-12", "realtime_end": "2025-12-12", "date": "2025-12-11", "value": "." }
  ]
}
```

| Campo | Tipo | Descripción |
|---|---|---|
| `date` | date (`YYYY-MM-DD`) | Día del valor |
| `value` | string | Valor como texto; `"."` cuando no hay dato |
| `realtime_start` / `realtime_end` | date | Período en que este valor fue el vigente (para series revisadas) |

**Particularidades:**

- **`value` es texto.** Hay que convertirlo a número; `"."` marca los días sin dato, por ejemplo feriados en Estados Unidos (notebook 4.2).
- **Calendarios distintos:** FRED sigue días hábiles de Estados Unidos y ArgentinaDatos los de Argentina. Al cruzarlos se pierden los días que no coinciden (notebook 5.1).
- **Demora (a confirmar, notebook 4.1 y 6):** las series diarias se publican con días de atraso.
- **Valores negativos:** el WTI cerró en negativo en abril de 2020; un check de calidad no debería exigir valores positivos.
- La clave de un valor es `series_id + date`.

## Esquema de los datos limpios

Resultado de la limpieza en la notebook. Todas las fechas son `datetime.date`.

### `dolar`: una fila por casa y día

| Columna | Tipo | Origen |
|---|---|---|
| `fecha` | date | `fecha` |
| `casa` | string | Casa pedida |
| `compra` | float | `compra` |
| `venta` | float | `venta` |
| `spread_pct` | float | `(venta / compra - 1) * 100` |

Clave: `casa`, `fecha`.

### `reservas` (y cualquier serie del BCRA): una fila por variable y día

| Columna | Tipo | Origen |
|---|---|---|
| `idVariable` | int | `results[].idVariable` |
| `fecha` | date | `results[].detalle[].fecha` |
| `valor` | float | `results[].detalle[].valor` |

Clave: `idVariable`, `fecha`.

### `fred_obs`: una fila por serie y día

| Columna | Tipo | Origen |
|---|---|---|
| `series_id` | string | Serie pedida |
| `fecha` | date | `date` |
| `value` | string | `value`, tal como viene |
| `valor` | float | `value` convertido; nulo si era `"."` |

Clave: `series_id`, `fecha`.

### Tablas derivadas

| Tabla | Qué es |
|---|---|
| `brecha` | Una fila por día con la brecha (%) del blue, MEP, CCL y cripto contra el oficial |
| `barril` | WTI en dólares, convertido a pesos con el oficial y con el CCL, para los días con dato en ambas fuentes |
| `brecha_reservas` | Brecha del CCL y reservas del BCRA por día |

## Frescura de los datos

La notebook mide cuántos días pasan entre hoy y el último dato disponible de cada fuente (sección 6). Ese atraso define cuántos días hacia atrás tiene que reprocesar cada corrida para no perder datos que llegan tarde. Completar con lo observado:

| Fuente | Último dato disponible | Días de atraso |
|---|---|---|
| ArgentinaDatos | | |
| BCRA (reservas) | | |
| FRED (WTI) | | |

## Convenciones

- **Fechas:** las tres fuentes publican valores diarios identificados por fecha, sin hora. Se manejan como `date`.
- **Nombres:** las columnas que vienen de las APIs conservan su nombre original; las derivadas están en español.
- **Credenciales:** la key de FRED se lee de la variable `FRED_API_KEY`, cargada desde el `.env` de la raíz del repo, que no se versiona.
- **Caché:** cada respuesta se guarda como JSON en `exploration/data/fintech/`, con su status HTTP. La carpeta `data` está en `.gitignore`.

## Cómo correr la exploración

1. Pedir la API key de FRED y agregarla al `.env` de la raíz del repo:

   ```
   FRED_API_KEY=tu_key
   ```

2. Instalar las dependencias en la venv de `exploration/`:

   ```bash
   pip install pandas requests matplotlib python-dotenv jupyter
   ```

3. Abrir y ejecutar `explorer_fintech.ipynb` desde la carpeta `exploration/`.

Para volver a pedir una respuesta, se borra su JSON en `data/fintech/`.

## Referencias

- [ArgentinaDatos: documentación de la API](https://argentinadatos.com/docs/operations/get-cotizaciones-dolares.html)
- [BCRA: catálogo de APIs](https://www.bcra.gob.ar/apis-banco-central/)
- [BCRA: manual de Estadísticas Monetarias v4.0](https://web2.bcra.gob.ar/Catalogo/Content/files/pdf/principales-variables-v4.pdf)
- [FRED: series/observations](https://fred.stlouisfed.org/docs/api/fred/series_observations.html)
- [FRED: series](https://fred.stlouisfed.org/docs/api/fred/series.html)
- [FRED: pedido de API key](https://fredaccount.stlouisfed.org/apikeys)
