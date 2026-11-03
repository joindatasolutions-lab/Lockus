# Notificaciones de Wialon

Crea una notificación en Wialon y agrega la acción **Enviar solicitud** (Send request). Selecciona POST o GET. Para POST configura la URL del servidor como `https://<ingress>/webhooks/wialon/<id>?k=<clave>`. Para GET termina la URL con `&`, de modo que la plantilla dinámica continúe la consulta: `https://<ingress>/webhooks/wialon/<id>?k=<clave>&`. Configura el contenido o plantilla según el método elegido.

Una persona autorizada puede consultar la clave con `gcloud secrets versions access latest --secret lockus-wialon-webhook-key`. No compartas ni registres su valor. El identificador de integración se muestra en el panel.

## Descubrir y mapear el formato

1. Envía un evento de prueba desde Wialon.
2. Una persona autorizada revisa la captura en `cargas_crudas_wialon`, incluidos `method`, `query`, `content_type` y `body_base64` (el cuerpo está codificado en Base64).
3. Identifica los nombres y el formato realmente recibidos; configura el JSON de **Mapeo de campos** en el panel y envía otra prueba. Los valores son nombres de parámetros recibidos, no etiquetas de Wialon.

Ejemplo ilustrativo, con nombres ficticios que deben sustituirse por los observados: `{"unit_id":"vehiculo","event_type":"tipo","occurred_at":"fecha","_timezone":"America/Mexico_City"}`.

| Campo canónico | Uso |
| --- | --- |
| `unit_id`, `unit_name` | Identificador o nombre de unidad; al menos uno obligatorio |
| `event_type` | Tipo de evento, obligatorio |
| `occurred_at` | Fecha obligatoria: epoch segundos o milisegundos, ISO 8601 o fecha local |
| `lat`, `lon`, `speed_kmh` | Números opcionales; aceptan coma decimal |
| `address`, `event_id` | Dirección e identificador externo opcionales |
| `_timezone` | Zona IANA para fecha sin zona; UTC por defecto |
| `_time_format` | Patrón opcional de `strptime` para interpretar fechas de texto |

Solo se han confirmado las etiquetas `%UNIT%` y `%SPEED%` en la documentación consultada. Los demás nombres de etiquetas y el formato temporal real de Wialon no están verificados; descúbrelos con capturas reales antes de configurar el mapeo.

Si no llega nada, comprueba que la integración esté activa, el ID y la clave, el método y la URL accesible desde Wialon, y que GET concatene correctamente los parámetros. Revisa `cargas_crudas_wialon` y el estado y `ultimo_error` de `eventos_entrada`: una captura presente con error de normalización indica que hay que corregir el mapeo o formato. Evita exponer la clave o cargas completas en registros de diagnóstico.
