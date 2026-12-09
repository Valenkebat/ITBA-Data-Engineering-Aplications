# Radar de riesgos naturales en la Patagonia

Pipeline exploratorio de datos que cruza focos de calor detectados por satélite, sismos y clima diario para cinco zonas turísticas de la Patagonia argentina: San Martín de los Andes, Bariloche, El Bolsón, Esquel y El Calafate.

Este documento describe las APIs que usa el proyecto, los endpoints y parámetros de cada una, el formato de sus respuestas y el esquema de los datos ya limpios.

## Índice

- [Fuentes de datos](#fuentes-de-datos)
- [NASA FIRMS: focos de calor](#nasa-firms-focos-de-calor)
- [USGS: sismos](#usgs-sismos)
- [Open-Meteo: clima diario](#open-meteo-clima-diario)
- [Esquema de los datos limpios](#esquema-de-los-datos-limpios)
- [Configuración del dominio](#configuración-del-dominio)
- [Convenciones](#convenciones)
- [Cómo correr el análisis exploratorio](#cómo-correr-el-análisis-exploratorio)
- [Referencias](#referencias)

## Fuentes de datos

| Fuente | Qué aporta | Autenticación | Filtro temporal | Formato |
|---|---|---|---|---|
| NASA FIRMS | Focos de calor detectados por el sensor VIIRS (satélite NOAA-20) | `MAP_KEY` gratuita | Fecha de inicio + cantidad de días | CSV |
| USGS Earthquake Catalog | Sismos con magnitud, profundidad y ubicación | Sin autenticación | `starttime` / `endtime` | GeoJSON |
| Open-Meteo | Clima diario por coordenada | Sin autenticación | `start_date` / `end_date` | JSON |

Las tres APIs aceptan una ventana de fechas, así que permiten extracción incremental (cada corrida pide solo su día) y backfill de períodos pasados.

## NASA FIRMS: focos de calor

FIRMS (Fire Information for Resource Management System) publica los puntos donde los satélites detectaron anomalías térmicas, en su mayoría incendios.

- **URL base:** `https://firms.modaps.eosdis.nasa.gov/api`
- **Autenticación:** `MAP_KEY` gratuita, que se pide con un correo en `https://firms.modaps.eosdis.nasa.gov/api/map_key/`. Va dentro del path, no en un header.
- **Límite de uso:** 5000 transacciones cada 10 minutos. Las consultas de varios días pueden contar como más de una transacción.

### Productos usados

FIRMS dejó de producir datos del satélite Suomi NPP el 2 de noviembre de 2026. El proyecto usa **NOAA-20**, que lleva el mismo sensor VIIRS con resolución de 375 m. El histórico de Suomi NPP sigue disponible, pero no se usa para mantener una sola fuente en toda la serie.

| Producto | Qué es | Cuándo se usa |
|---|---|---|
| `VIIRS_NOAA20_SP` | Standard Processing: datos procesados y definitivos, publicados con unos meses de demora | Períodos que ya cubre |
| `VIIRS_NOAA20_NRT` | Near Real-Time: disponible en horas, se reemplaza por SP cuando este sale | Días recientes que SP todavía no cubre |

### Endpoint 1: disponibilidad de datos

Indica qué rango de fechas cubre cada producto. Se usa para elegir entre SP y NRT.

```
GET /data_availability/csv/{MAP_KEY}/all
```

Columnas que usa el proyecto:

| Columna | Tipo | Descripción |
|---|---|---|
| `data_id` | string | Identificador del producto, por ejemplo `VIIRS_NOAA20_SP` |
| `min_date` | date (`YYYY-MM-DD`) | Primer día disponible |
| `max_date` | date (`YYYY-MM-DD`) | Último día disponible |

### Endpoint 2: focos por área

```
GET /area/csv/{MAP_KEY}/{SOURCE}/{AREA}/{DAY_RANGE}/{DATE}
```

| Parámetro | Ejemplo | Descripción |
|---|---|---|
| `SOURCE` | `VIIRS_NOAA20_SP` | Producto a consultar |
| `AREA` | `-75,-55.5,-62,-36` | Caja `oeste,sur,este,norte` en grados decimales |
| `DAY_RANGE` | `5` | Cantidad de días a devolver. El proyecto usa como máximo 5 por llamada |
| `DATE` | `2025-01-15` | Primer día de la ventana. Devuelve de `DATE` a `DATE + DAY_RANGE - 1`. Si se omite, devuelve los días más recientes |

Ejemplo:

```
GET https://firms.modaps.eosdis.nasa.gov/api/area/csv/{MAP_KEY}/VIIRS_NOAA20_SP/-75,-55.5,-62,-36/5/2025-01-15
```

**Respuesta:** CSV con encabezado, una fila por foco. Si no hay focos, devuelve solo el encabezado.

| Columna | Tipo | Descripción |
|---|---|---|
| `latitude` | float | Latitud del centro del píxel |
| `longitude` | float | Longitud del centro del píxel |
| `bright_ti4` | float | Temperatura de brillo del canal I-4, en kelvin |
| `scan` | float | Tamaño del píxel en dirección de barrido, en km |
| `track` | float | Tamaño del píxel en dirección de la órbita, en km |
| `acq_date` | date (`YYYY-MM-DD`) | Fecha de detección, en UTC |
| `acq_time` | int (`HHMM`) | Hora de detección en UTC, sin ceros a la izquierda: `342` es 03:42 |
| `satellite` | string | Satélite que detectó el foco |
| `instrument` | string | Sensor (`VIIRS`) |
| `confidence` | string | Confianza de la detección: `l` (baja), `n` (nominal), `h` (alta) |
| `version` | string | Versión del algoritmo; distingue SP de NRT |
| `bright_ti5` | float | Temperatura de brillo del canal I-5, en kelvin |
| `frp` | float | Fire Radiative Power: energía que emite el fuego, en megawatts |
| `daynight` | string | `D` si la detección fue de día, `N` si fue de noche |

**Particularidades:**

- Con una `MAP_KEY` inválida la API responde `200` con un mensaje de texto en lugar del CSV. El extractor valida que la respuesta empiece con `latitude`.
- La caja de la Patagonia incluye territorio chileno. Los focos se asignan después a las zonas de interés.
- Un foco no trae identificador propio. La clave candidata es `latitude + longitude + acq_date + acq_time + satellite`.

## USGS: sismos

Catálogo mundial de sismos del Servicio Geológico de Estados Unidos, basado en el estándar FDSN.

- **URL base:** `https://earthquake.usgs.gov/fdsnws/event/1`
- **Autenticación:** no requiere.
- **Límite:** una consulta puede devolver hasta 20.000 eventos; si los supera, la API responde con error y hay que partir la ventana.

### Endpoint: consulta de eventos

```
GET /query
```

| Parámetro | Ejemplo | Descripción |
|---|---|---|
| `format` | `geojson` | Formato de la respuesta |
| `starttime` | `2025-01-15` | Inicio de la ventana, en UTC |
| `endtime` | `2025-01-16` | Fin de la ventana, en UTC. El proyecto pasa el día siguiente a las 00:00 para cubrir el día completo |
| `minlatitude` / `maxlatitude` | `-55.5` / `-36` | Límites de latitud |
| `minlongitude` / `maxlongitude` | `-75` / `-62` | Límites de longitud |
| `orderby` | `time-asc` | Orden cronológico ascendente |

Ejemplo:

```
GET https://earthquake.usgs.gov/fdsnws/event/1/query?format=geojson&starttime=2025-01-15&endtime=2025-01-16&minlatitude=-55.5&maxlatitude=-36&minlongitude=-75&maxlongitude=-62&orderby=time-asc
```

**Respuesta:** un `FeatureCollection` de GeoJSON. Cada sismo es un `Feature`:

```json
{
  "type": "Feature",
  "id": "us7000abcd",
  "properties": { "mag": 4.6, "place": "...", "time": 1736950000000, "...": "..." },
  "geometry": { "type": "Point", "coordinates": [-71.2, -38.9, 120.5] }
}
```

`geometry.coordinates` es `[longitud, latitud, profundidad_km]`, en ese orden.

Campos de `properties` que usa el proyecto:

| Campo | Tipo | Descripción |
|---|---|---|
| `mag` | float | Magnitud |
| `magType` | string | Escala de magnitud (`mb`, `mww`, `ml`, etc.) |
| `place` | string | Descripción textual de la ubicación |
| `time` | int | Momento del sismo, en milisegundos desde 1970 (UTC) |
| `updated` | int | Última actualización del evento, en milisegundos desde 1970 (UTC) |
| `status` | string | `automatic` o `reviewed` |
| `type` | string | Tipo de evento (`earthquake`, `quarry blast`, etc.) |
| `sig` | int | Significancia del evento (0 a 1000) |
| `net` | string | Red sismológica que aportó el dato |

El resto de los campos (`url`, `detail`, `felt`, `cdi`, `mmi`, `alert`, `tsunami`, `code`, `ids`, `sources`, `types`, `nst`, `dmin`, `rms`, `gap`, `title`, `tz`) se conserva en la capa cruda pero no se usa en el análisis.

**Particularidades:**

- `id` es el identificador único del evento.
- USGS revisa los eventos después de publicarlos: un mismo `id` puede cambiar de magnitud o pasar de `automatic` a `reviewed`. Los cambios se detectan con `updated`.
- La cobertura en la Patagonia es baja para sismos pequeños: el catálogo es más completo a partir de magnitud 4 aproximadamente.

## Open-Meteo: clima diario

API de clima abierta que entrega variables diarias por coordenada. El proyecto usa dos endpoints según la antigüedad de la fecha.

- **Autenticación:** no requiere para uso no comercial.
- **Errores:** responde `400` con un objeto JSON que describe el error.

| Endpoint | URL | Cuándo se usa |
|---|---|---|
| Historical Weather API | `https://archive-api.open-meteo.com/v1/archive` | Períodos pasados. Se basa en el reanálisis ERA5, con unos 5 días de demora |
| Forecast API | `https://api.open-meteo.com/v1/forecast` | Días recientes que el archivo todavía no cubre |

### Parámetros

| Parámetro | Ejemplo | Descripción |
|---|---|---|
| `latitude` / `longitude` | `-41.133` / `-71.310` | Coordenada a consultar |
| `start_date` / `end_date` | `2025-01-15` | Ventana de fechas, inclusive |
| `daily` | `temperature_2m_max,...` | Variables diarias, separadas por coma |
| `timezone` | `GMT` | Zona horaria con la que se arman los días. Es obligatorio al pedir variables diarias |
| `wind_speed_unit` | `kmh` | Unidad del viento |

Ejemplo:

```
GET https://archive-api.open-meteo.com/v1/archive?latitude=-41.133&longitude=-71.310&start_date=2025-01-15&end_date=2025-01-15&daily=temperature_2m_max,relative_humidity_2m_min,wind_speed_10m_max,wind_gusts_10m_max,precipitation_sum&timezone=GMT&wind_speed_unit=kmh
```

### Respuesta

```json
{
  "latitude": -41.1,
  "longitude": -71.3,
  "elevation": 893.0,
  "timezone": "GMT",
  "daily_units": { "time": "iso8601", "temperature_2m_max": "°C", "...": "..." },
  "daily": {
    "time": ["2025-01-15"],
    "temperature_2m_max": [27.4],
    "relative_humidity_2m_min": [22],
    "wind_speed_10m_max": [31.2],
    "wind_gusts_10m_max": [58.0],
    "precipitation_sum": [0.0]
  }
}
```

`daily` trae listas paralelas: la posición `i` de cada lista corresponde al día `time[i]`.

| Variable | Unidad | Descripción |
|---|---|---|
| `temperature_2m_max` | °C | Temperatura máxima del día a 2 m |
| `relative_humidity_2m_min` | % | Humedad relativa mínima del día a 2 m |
| `wind_speed_10m_max` | km/h | Velocidad máxima del viento a 10 m |
| `wind_gusts_10m_max` | km/h | Ráfaga máxima a 10 m |
| `precipitation_sum` | mm | Precipitación total del día |

**Particularidades:**

- `latitude`, `longitude` y `elevation` de la respuesta son los del punto de grilla más cercano, no exactamente los pedidos.
- ERA5 tiene una resolución de unos 25 km: en zonas de montaña suaviza máximas, mínimas y vientos.

## Esquema de los datos limpios

Resultado de las funciones de limpieza del análisis exploratorio. Todas las fechas y horas están en UTC.

### `firms`: un registro por foco detectado

| Columna | Tipo | Origen |
|---|---|---|
| Columnas originales de FIRMS | ver tabla de FIRMS | API |
| `source` | string | Producto consultado (`VIIRS_NOAA20_SP` o `VIIRS_NOAA20_NRT`) |
| `acq_datetime_utc` | datetime UTC | `acq_date` + `acq_time` |
| `acq_date` | date | Convertida desde texto |
| `zona` | string, nullable | Zona cuya caja contiene el foco; nulo si no cae en ninguna |
| `verano` | string | Verano al que pertenece la fecha (`2024-25`, etc.) |
| `dia_temporada` | int | Días desde el inicio del verano (0 = 1 de diciembre) |

Clave candidata: `latitude`, `longitude`, `acq_datetime_utc`, `satellite`.

### `usgs`: un registro por sismo

| Columna | Tipo | Origen |
|---|---|---|
| `event_id` | string | `id` del feature |
| `time_utc` | datetime UTC | `time` |
| `updated_utc` | datetime UTC | `updated` |
| `mag` | float | API |
| `magType` | string | API |
| `place` | string | API |
| `status` | string | API |
| `type` | string | API |
| `latitude` | float | `geometry.coordinates[1]` |
| `longitude` | float | `geometry.coordinates[0]` |
| `depth_km` | float | `geometry.coordinates[2]` |
| `sig` | int | API |
| `net` | string | API |
| `zona` | string, nullable | Zona que contiene el epicentro |
| `verano` | string | Verano al que pertenece la fecha |

Clave: `event_id`.

### `meteo`: un registro por zona y día

| Columna | Tipo | Origen |
|---|---|---|
| `zona` | string | Zona consultada |
| `fecha` | date | `daily.time` |
| `temperature_2m_max` | float | API |
| `relative_humidity_2m_min` | float | API |
| `wind_speed_10m_max` | float | API |
| `wind_gusts_10m_max` | float | API |
| `precipitation_sum` | float | API |
| `verano` | string | Verano al que pertenece la fecha |
| `dia_temporada` | int | Días desde el inicio del verano |

Clave: `zona`, `fecha`.

## Configuración del dominio

### Área de estudio

Caja de la Patagonia usada en FIRMS y USGS: `oeste=-75, sur=-55.5, este=-62, norte=-36`.

### Zonas de interés

Las cajas son aproximadas y se ajustan a partir del análisis exploratorio. La coordenada central es la que se usa para consultar el clima.

| Zona | Provincia | Latitud | Longitud | Caja (oeste, sur, este, norte) |
|---|---|---|---|---|
| `san_martin_de_los_andes` | Neuquén | -40.157 | -71.353 | -71.8, -40.5, -70.9, -39.8 |
| `bariloche` | Río Negro | -41.133 | -71.310 | -72.0, -41.5, -70.9, -40.8 |
| `el_bolson` | Río Negro | -41.964 | -71.535 | -71.9, -42.3, -71.2, -41.6 |
| `esquel` | Chubut | -42.911 | -71.319 | -71.9, -43.4, -70.9, -42.6 |
| `el_calafate` | Santa Cruz | -50.338 | -72.265 | -73.6, -50.8, -71.6, -49.9 |

### Veranos analizados

Verano meteorológico, de diciembre a febrero:

| Verano | Inicio | Fin |
|---|---|---|
| `2023-24` | 2023-12-01 | 2024-02-29 |
| `2024-25` | 2024-12-01 | 2025-02-28 |
| `2025-26` | 2025-12-01 | 2026-02-28 |

## Convenciones

- **Zona horaria:** todo se maneja en UTC. FIRMS y USGS ya entregan UTC, y a Open-Meteo se le pide `timezone=GMT` para que los días coincidan.
- **Ventanas:** cada consulta cubre días completos en UTC.
- **Nombres:** las columnas que vienen de las APIs conservan su nombre original; las derivadas están en español.
- **Credenciales:** la `MAP_KEY` se lee de la variable de entorno `FIRMS_MAP_KEY`, cargada desde un archivo `.env` que no se versiona. El repositorio incluye un `.env.example`.

## Cómo correr el análisis exploratorio

1. Pedir la `MAP_KEY` de FIRMS.
2. Crear un archivo `.env` junto a la notebook:

   ```
   FIRMS_MAP_KEY=tu_key
   ```

3. Instalar las dependencias:

   ```bash
   pip install pandas requests matplotlib python-dotenv jupyter
   ```

4. Abrir y ejecutar `eda_radar_patagonia.ipynb`.

Las respuestas de las APIs se guardan en `data/eda/` como un CSV por fuente y por verano. Para volver a descargar una fuente, se borra su CSV.

## Referencias

- [NASA FIRMS: API de área](https://firms.modaps.eosdis.nasa.gov/api/area/csv)
- [NASA FIRMS: pedido de MAP_KEY](https://firms.modaps.eosdis.nasa.gov/api/map_key/)
- [Transición desde Suomi NPP VIIRS](https://www.earthdata.nasa.gov/news/blog/transitioning-from-s-npp-viirs-omps-what-nasa-firms-users-need-know)
- [USGS: servicio de consulta de eventos](https://earthquake.usgs.gov/fdsnws/event/1/)
- [USGS: formato GeoJSON del catálogo](https://earthquake.usgs.gov/earthquakes/feed/v1.0/geojson.php)
- [Open-Meteo: Historical Weather API](https://open-meteo.com/en/docs/historical-weather-api)
- [Open-Meteo: Forecast API](https://open-meteo.com/en/docs)
