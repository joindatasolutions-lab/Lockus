#!/usr/bin/env bash
# Conecta Pub/Sub con los workers: Pub/Sub solo DESPIERTA a los workers (los eventos viven en PostgreSQL).
# Crea (si faltan) la cuenta de servicio que firma las llamadas internas, sus permisos, las suscripciones push
# hacia event-worker y messaging-worker, y pone PUBSUB_MODE=gcp en los 4 servicios. Es repetible.
#
# Si luego aplica Terraform (scheduler.tf declara la misma cuenta lockus-scheduler), importe primero:
#   terraform -chdir=infra/terraform import google_service_account.scheduler \
#     projects/<proyecto>/serviceAccounts/lockus-scheduler@<proyecto>.iam.gserviceaccount.com
# Lo ejecuta UNA PERSONA (crea permisos en el proyecto).  Uso: bash scripts/configurar_pubsub.sh
set -euo pipefail
set -a
. ./.env
set +a
: "${GCP_PROJECT_ID:?defina GCP_PROJECT_ID en .env}"
REGION="${GCP_REGION:-us-central1}"
PROYECTO="$GCP_PROJECT_ID"
NUMERO="$(gcloud projects describe "$PROYECTO" --format='value(projectNumber)')"
CUENTA="lockus-scheduler@${PROYECTO}.iam.gserviceaccount.com"
RUNTIME="serviceAccount:${NUMERO}-compute@developer.gserviceaccount.com"
AGENTE_PUBSUB="serviceAccount:service-${NUMERO}@gcp-sa-pubsub.iam.gserviceaccount.com"

if gcloud iam service-accounts describe "$CUENTA" --project "$PROYECTO" > /dev/null 2>&1; then
  echo "ya existe: $CUENTA"
else
  gcloud iam service-accounts create lockus-scheduler --project "$PROYECTO" \
    --display-name "Lockus scheduler invoker" > /dev/null
  echo "creada: $CUENTA"
fi

# Permiso para que Pub/Sub firme el token OIDC en nombre de la cuenta.
gcloud iam service-accounts add-iam-policy-binding "$CUENTA" --project "$PROYECTO" \
  --member="$AGENTE_PUBSUB" --role="roles/iam.serviceAccountTokenCreator" > /dev/null
echo "token OIDC permitido para el agente de Pub/Sub"

# Permiso de publicar en los topics para la cuenta de ejecucion de los servicios (minimo privilegio por topic).
for topic in lockus-inbound-events lockus-outbound-events lockus-inbound-raw lockus-dlq; do
  gcloud pubsub topics add-iam-policy-binding "$topic" --project "$PROYECTO" \
    --member="$RUNTIME" --role="roles/pubsub.publisher" > /dev/null
  echo "puede publicar en: $topic"
done

for par in "lockus-inbound-events:event-worker" "lockus-outbound-events:messaging-worker"; do
  topic="${par%%:*}"
  svc="${par##*:}"
  url="$(gcloud run services describe "lockus-$svc" --project "$PROYECTO" --region "$REGION" --format 'value(status.url)')"
  gcloud run services add-iam-policy-binding "lockus-$svc" --project "$PROYECTO" --region "$REGION" \
    --member="serviceAccount:$CUENTA" --role="roles/run.invoker" > /dev/null
  sub="${topic}-push"
  if gcloud pubsub subscriptions describe "$sub" --project "$PROYECTO" > /dev/null 2>&1; then
    gcloud pubsub subscriptions update "$sub" --project "$PROYECTO" \
      --push-endpoint "$url/internal/pubsub/push" --push-auth-service-account "$CUENTA" \
      --push-auth-token-audience "$url" > /dev/null
    echo "actualizada: $sub -> lockus-$svc"
  else
    gcloud pubsub subscriptions create "$sub" --project "$PROYECTO" --topic "$topic" \
      --push-endpoint "$url/internal/pubsub/push" --push-auth-service-account "$CUENTA" \
      --push-auth-token-audience "$url" --ack-deadline 60 \
      --min-retry-delay 10s --max-retry-delay 600s > /dev/null
    echo "creada: $sub -> lockus-$svc"
  fi
done

for svc in platform-api integration-ingress event-worker messaging-worker; do
  gcloud run services update "lockus-$svc" --project "$PROYECTO" --region "$REGION" \
    --update-env-vars "PUBSUB_MODE=gcp,GCP_PROJECT_ID=$PROYECTO" --quiet > /dev/null
  echo "PUBSUB_MODE=gcp en lockus-$svc"
done
echo "Listo. Un mensaje nuevo ya debe despertar al procesador."
