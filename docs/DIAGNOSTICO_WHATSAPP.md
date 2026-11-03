# Puesta en marcha y diagnóstico de WhatsApp (agente y alertas)

Escrito después de la primera conexión real. Sirve para saber en qué etapa se cortó un mensaje y qué hacer.

## Recorrido de un mensaje del contacto al agente

| # | Etapa | Dónde comprobarla | Se ve bien cuando |
|---|---|---|---|
| 1 | Meta entrega el mensaje al webhook | Registros de `lockus-integration-ingress`, `POST /webhooks/meta` | Hay un POST con 200 |
| 2 | El ingress lo guarda | Tabla `eventos_entrada` (origen `meta`) | Una fila nueva; pasa de `pending` a `processed` |
| 3 | Pub/Sub despierta al procesador | Registros de `lockus-event-worker`, `/internal/pubsub/push` | Responde 204 |
| 4 | Se guarda el mensaje y corre el agente | Tablas `mensajes_entrantes` y `ejecuciones_ia` | Una ejecución con estado `ok` y tokens mayores que 0 |
| 5 | La respuesta queda en cola de envío | Tablas `mensajes_salientes` (`queued`) y `eventos_salida` (`pending`) | Filas nuevas |
| 6 | Pub/Sub despierta al procesador de envíos | Registros de `lockus-messaging-worker`, `/internal/pubsub/push` | Responde 204 |
| 7 | Se envía a Meta | `mensajes_salientes.estado` y `codigo_fallo` | Estado `sent` y un `wamid` |

El mensaje del contacto solo llega si el contacto existe en la organización, tiene consentimiento `opt_in` y la conversación se abre con su mensaje. Con la organización en modo prueba, solo reciben respuesta los números de `numeros_prueba`.

## Fallos encontrados y su causa

| Síntoma | Causa | Solución |
|---|---|---|
| Meta no pudo verificar la URL del webhook (403) | `deploy.sh` usaba `--no-allow-unauthenticated` y borraba el acceso público del ingress en cada despliegue | Quitado de `deploy.sh`. Reabrir con `bash scripts/publicar_ingress.sh` |
| No llega ningún POST de mensajes reales | App de Meta sin publicar (modo desarrollo) | Publicar la app en Meta (política de privacidad, ícono, categoría) |
| Siguen sin llegar mensajes con la app publicada | La cuenta de WhatsApp no estaba suscrita a la app | `POST /<ID de la cuenta>/subscribed_apps` desde el Explorador de la API Graph, con la app y los permisos `whatsapp_business_management` y `whatsapp_business_messaging` |
| El POST llega (200) pero no se guarda nada | La organización no tenía `id_numero_telefono_meta`, y el ingress descarta en silencio los eventos de números que no reconoce | Completar `organizaciones.id_numero_telefono_meta` con el ID del número |
| El evento queda `pending`, sin procesar | Los servicios corrían con `PUBSUB_MODE=fake` y no existían suscripciones push | `bash scripts/configurar_pubsub.sh` y `PUBSUB_MODE=gcp` (ya está en `deploy.sh`) |
| `ejecuciones_ia` en `error`, 0 tokens, ~110 ms | La clave de OpenAI estaba guardada duplicada (453 caracteres, `sk-` tres veces) por el pegado en la terminal | `cargar_secretos_openai.sh` ahora limpia el pegado y rechaza claves con formato incorrecto |
| El agente responde (`ok`) pero la respuesta no sale | El camino del agente no avisaba al procesador de envíos | `ai/gateway.py` publica el aviso después de confirmar la respuesta |
| La respuesta termina en `failed` con `provider_rejected:10` | Meta: `(#10) Viewer cannot access the provided Paid Message Account <ID>`. El usuario del sistema no tiene acceso efectivo a la cuenta de WhatsApp | Ver abajo |

## Error `provider_rejected:10` de Meta

El usuario del sistema dueño del token (`Loockus Backend`) debe tener asignada **la misma cuenta de WhatsApp** a la que pertenece el número, con control total.

1. Obtener el ID de la cuenta: abrir el Administrador de WhatsApp; la URL trae `asset_id=<ID>`.
2. Configuración del negocio, Cuentas de WhatsApp, abrir esa cuenta, **Asignar personas**.
3. Elegir el usuario del sistema y activar el control total.
4. Generar un token nuevo para ese usuario del sistema (permisos `whatsapp_business_messaging` y `whatsapp_business_management`, caducidad nunca) y cargarlo con `bash scripts/actualizar_token_meta.sh`.

Los tokens ya emitidos no siempre reflejan una asignación nueva: tras asignar la cuenta, genere uno nuevo.

El código de error de Meta queda guardado en `mensajes_salientes.codigo_fallo` (por ejemplo `provider_rejected:10`).

## Secretos y quién los ejecuta

| Qué | Script | Notas |
|---|---|---|
| Credenciales de Meta | `cargar_secretos_meta.sh` | Lee `credential_whatsapp.env`; solo una persona. Reescribe también el token de verificación |
| Solo el token de Meta | `actualizar_token_meta.sh` | Pide el token por teclado |
| Wialon | `cargar_secretos_wialon.sh` y `activar_wialon.sh` | Genera la clave del webhook; no se imprime |
| OpenAI | `cargar_secretos_openai.sh <modelo>` y `activar_openai.sh` | Pegar la clave una sola vez |
| Pub/Sub | `configurar_pubsub.sh` | Crea la cuenta `lockus-scheduler`; antes de aplicar Terraform hay que importarla |
| Acceso público del ingress | `publicar_ingress.sh` | Pide escribir PUBLICAR |

## Notas

- El token de verificación del webhook que usa Meta es la versión más reciente del secreto `lockus-meta-webhook-verify-token`. Si se vuelve a ejecutar `cargar_secretos_meta.sh`, vuelve al valor del archivo.
- Una rotación de clave de Wialon tarda hasta 5 minutos en aplicarse (caché de autenticación del ingress).
- Las respuestas en cola que ya no interesan se descartan marcándolas `expired` (mensaje) e `ignored` (evento de salida).
- Sin tarifas oficiales cargadas, el tope diario de gasto en dólares no frena nada; actúa el tope por número de ejecuciones (`AI_DAILY_RUNS_CAP_DEFAULT`).
