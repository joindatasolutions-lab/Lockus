# Plan de despliegue

Todo se ejecuta desde la raíz del proyecto, en Git Bash. Las partes A y B las ejecuta una persona: crean secretos, permisos y recursos en el proyecto de GCP.

## Antes de empezar

- Inicia sesión en gcloud: `gcloud auth login`.
- `.env` tiene `GCP_PROJECT_ID`, y `credential_whatsapp.env` tiene las credenciales de Meta.
- Si el proxy a la base no está activo: `bash scripts/proxy_up.sh`.

## Parte A: cerrar el paso 10 y desplegar

| # | Comando | Qué hace |
|---|---|---|
| 1 | `bash scripts/cargar_secretos_meta.sh` | Sube las credenciales de Meta a Secret Manager, sin mostrarlas. |
| 2 | `bash scripts/preparar_secretos_runtime.sh` | Crea la clave de cifrado de contraseñas y da acceso a la cuenta de servicio de Cloud Run. |
| 3 | `bash scripts/deploy.sh` | Construye la imagen con Cloud Build y despliega los 4 servicios. Se detiene si falta el secreto del punto 2. |
| 4 | `bash scripts/smoke_cloud.sh panel` | Comprueba que los 4 servicios respondan y que el panel cargue en `/clientes`. |

La migración de IA (`cd86945dbfd0`) ya está aplicada en la base real.
Si todo sale bien, se pone el tag `step-10-events-rules`.

## Parte B: Terraform (Scheduler, alertas y presupuesto)

Dos variables no tienen valor por defecto y hay que exportarlas antes:

- `TF_VAR_billing_account_id`: ID de la cuenta de facturación, sin el prefijo `billingAccounts/`.
- `TF_VAR_notification_channel_id`: nombre completo de un canal de notificaciones de Cloud Monitoring que ya exista.

Luego:

1. `bash scripts/tf.sh plan`: revisa lo que va a crear.
2. `bash scripts/tf.sh apply`: aplica los cambios.

`tf.sh apply` usa `-auto-approve` y actualiza una línea de `.env`. Revisa siempre el `plan` antes.

## Parte C: opcionales

- WhatsApp real: `bash scripts/activar_meta.sh`. Las organizaciones arrancan en modo prueba y solo reciben mensajes los números de `numeros_prueba`.
- Webhooks públicos: `bash scripts/publicar_ingress.sh` (pide escribir PUBLICAR). Solo hace falta cuando Meta y Wialon deban llamar a las URLs.

## Pendientes antes del uso real

- Cargar las tarifas oficiales de OpenAI y de WhatsApp MX. Sin ellas los costos aparecen como "tarifa pendiente" y el tope de gasto en dólares no frena nada. El tope por número de ejecuciones (`AI_DAILY_RUNS_CAP_DEFAULT`) sí funciona sin tarifas.
- Crear el usuario super_admin con `bootstrap_super_admin`, si aún no existe en la base real.
- Revisar `docs/SALIDA_A_PRODUCCION.md`.
- Una rotación de la clave de un webhook de Wialon tarda hasta 5 minutos en aplicarse (caché de autenticación del ingress).

## Si algo sale mal

Un mal despliegue se revierte con:

`gcloud run services update-traffic lockus-<servicio> --to-revisions=<revisión>=100`

El detalle de cada caída está en `docs/RUNBOOKS.md`.
