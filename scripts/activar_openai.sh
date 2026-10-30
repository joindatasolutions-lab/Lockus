#!/usr/bin/env bash
# Activa el agente con OpenAI REAL (AI_PROVIDER=openai) en los 4 servicios de Cloud Run.
# Lo ejecuta UNA PERSONA, despues de: cargar_secretos_openai.sh y deploy.sh.
# Antes de uso real cargue las tarifas de OpenAI en el panel (Tarifas); mientras tanto el tope
# por numero de ejecuciones (AI_DAILY_RUNS_CAP_DEFAULT) limita el gasto.
# Uso: bash scripts/activar_openai.sh
set -euo pipefail
set -a
. ./.env
set +a
: "${GCP_PROJECT_ID:?defina GCP_PROJECT_ID en .env}"
REGION="${GCP_REGION:-us-central1}"
for secreto in lockus-openai-api-key lockus-openai-model; do
  gcloud secrets describe "$secreto" --project "$GCP_PROJECT_ID" > /dev/null 2>&1 \
    || { echo "Falta el secreto $secreto: ejecute antes bash scripts/cargar_secretos_openai.sh <modelo>"; exit 1; }
done
SECRETOS="OPENAI_API_KEY=lockus-openai-api-key:latest,OPENAI_MODEL=lockus-openai-model:latest"
for svc in platform-api integration-ingress event-worker messaging-worker; do
  gcloud run services update "lockus-$svc" --project "$GCP_PROJECT_ID" --region "$REGION" \
    --update-env-vars "AI_PROVIDER=openai" --update-secrets "$SECRETOS" --quiet
done
echo "Agente con OpenAI activado."
