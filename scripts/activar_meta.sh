#!/usr/bin/env bash
# Activa WhatsApp REAL (Meta Cloud API) en los 4 servicios de Cloud Run con los secretos de Secret Manager.
# Lo ejecuta UNA PERSONA, despues de: cargar_secretos_meta.sh, preparar_secretos_runtime.sh y deploy.sh.
# El modo prueba de las organizaciones queda ENCENDIDO por defecto: solo reciben mensajes los
# numeros activos de `numeros_prueba` hasta que un admin apague el modo prueba de su organizacion.
# Uso: bash scripts/activar_meta.sh
set -euo pipefail
set -a
. ./.env
set +a
: "${GCP_PROJECT_ID:?defina GCP_PROJECT_ID en .env}"
REGION="${GCP_REGION:-us-central1}"
for secreto in lockus-meta-phone-number-id lockus-meta-access-token lockus-meta-app-secret lockus-meta-webhook-verify-token; do
  gcloud secrets describe "$secreto" --project "$GCP_PROJECT_ID" > /dev/null 2>&1 \
    || { echo "Falta el secreto $secreto: ejecute antes bash scripts/cargar_secretos_meta.sh"; exit 1; }
done
SECRETOS="META_PHONE_NUMBER_ID=lockus-meta-phone-number-id:latest"
SECRETOS="$SECRETOS,META_ACCESS_TOKEN=lockus-meta-access-token:latest"
SECRETOS="$SECRETOS,META_APP_SECRET=lockus-meta-app-secret:latest"
SECRETOS="$SECRETOS,META_WEBHOOK_VERIFY_TOKEN=lockus-meta-webhook-verify-token:latest"
for svc in platform-api integration-ingress event-worker messaging-worker; do
  gcloud run services update "lockus-$svc" --project "$GCP_PROJECT_ID" --region "$REGION" \
    --update-env-vars "WHATSAPP_PROVIDER=meta" --update-secrets "$SECRETOS" --quiet
done
echo "Meta activado. Siguiente (si Meta debe llamar a tus webhooks): bash scripts/publicar_ingress.sh"
