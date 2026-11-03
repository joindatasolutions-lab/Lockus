#!/usr/bin/env bash
# Nota: usa --update-* (no --set-*) para que lo activado a mano (Meta, Wialon) sobreviva a cada despliegue.
# No usa --no-allow-unauthenticated: ese indicador BORRARIA el acceso publico del ingress
# (publicar_ingress.sh) en cada despliegue. Un servicio nuevo nace privado; uno existente conserva su politica.
# Construye la imagen con Cloud Build y despliega los 4 servicios en Cloud Run (entorno unico). Sin Docker local.
set -euo pipefail
if [[ -z "${GCP_PROJECT_ID:-}" ]]; then
  set -a
  . ./.env
  set +a
fi
PROJECT="$GCP_PROJECT_ID"
REGION="${GCP_REGION:-us-central1}"
IMAGE="${REGION}-docker.pkg.dev/${PROJECT}/lockus/lockus:latest"
if ! gcloud secrets describe lockus-password-encryption-key --project "$PROJECT" > /dev/null 2>&1; then
  echo "Falta el secreto lockus-password-encryption-key: ejecute antes bash scripts/preparar_secretos_runtime.sh"
  exit 1
fi
gcloud builds submit --project "$PROJECT" --tag "$IMAGE" .
for svc in platform-api integration-ingress event-worker messaging-worker; do
  pool="$(python -c "import json; print(json.load(open('infra/connection_budget.json'))['services']['$svc']['pool_size_max'])")"
  maxi="$(python -c "import json; print(json.load(open('infra/connection_budget.json'))['services']['$svc']['max_instances'])")"
  conc="$(python -c "import json; print(json.load(open('infra/connection_budget.json'))['services']['$svc']['concurrency'])")"
  service_url="$(gcloud run services describe "lockus-$svc" --project "$PROJECT" --region "$REGION" --format="value(status.url)")"
  gcloud run deploy "lockus-$svc" --project "$PROJECT" --region "$REGION" --image "$IMAGE" \
    --max-instances "$maxi" --concurrency "$conc" \
    --add-cloudsql-instances "$CLOUDSQL_INSTANCE_CONNECTION_NAME" \
    --update-env-vars "ENVIRONMENT=cloud,LOCKUS_SERVICE=$svc,DB_USER=lockus_app,DB_NAME=lockus,CLOUDSQL_INSTANCE_CONNECTION_NAME=$CLOUDSQL_INSTANCE_CONNECTION_NAME,COOKIE_SECURE=true,INTERNAL_AUTH_MODE=oidc,PUBSUB_MODE=gcp,GCP_PROJECT_ID=$PROJECT,INTERNAL_OIDC_AUDIENCE=$service_url,INTERNAL_OIDC_SERVICE_ACCOUNT=lockus-scheduler@${PROJECT}.iam.gserviceaccount.com,DB_POOL_SIZE_MAX=$pool" \
    --update-secrets "DB_PASSWORD=lockus-db-password:latest,PASSWORD_ENCRYPTION_KEY=lockus-password-encryption-key:latest" --quiet
done
