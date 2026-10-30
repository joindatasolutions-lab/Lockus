#!/usr/bin/env bash
# Activa Wialon REAL (modo live) en los 4 servicios de Cloud Run con los secretos de Secret Manager.
# Lo ejecuta UNA PERSONA, despues de: cargar_secretos_wialon.sh y deploy.sh.
# En la integracion (panel -> Integraciones) usa estos nombres como referencias:
#   secret_ref = WIALON_TOKEN_MAIN        webhook_secret_ref = WIALON_WEBHOOK_KEY_MAIN
# Uso: bash scripts/activar_wialon.sh
set -euo pipefail
set -a
. ./.env
set +a
: "${GCP_PROJECT_ID:?defina GCP_PROJECT_ID en .env}"
REGION="${GCP_REGION:-us-central1}"
for secreto in lockus-wialon-token lockus-wialon-base-url lockus-wialon-webhook-key; do
  gcloud secrets describe "$secreto" --project "$GCP_PROJECT_ID" > /dev/null 2>&1 \
    || { echo "Falta el secreto $secreto: ejecute antes bash scripts/cargar_secretos_wialon.sh"; exit 1; }
done
SECRETOS="WIALON_TOKEN_MAIN=lockus-wialon-token:latest"
SECRETOS="$SECRETOS,WIALON_BASE_URL=lockus-wialon-base-url:latest"
SECRETOS="$SECRETOS,WIALON_WEBHOOK_KEY_MAIN=lockus-wialon-webhook-key:latest"
for svc in platform-api integration-ingress event-worker messaging-worker; do
  gcloud run services update "lockus-$svc" --project "$GCP_PROJECT_ID" --region "$REGION" \
    --update-env-vars "WIALON_MODE=live" --update-secrets "$SECRETOS" --quiet
done
echo "Wialon activado. Siguiente: bash scripts/publicar_ingress.sh (si Wialon debe llamar al webhook)."
