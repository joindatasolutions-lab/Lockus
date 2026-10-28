#!/usr/bin/env bash
# Construye la imagen con Cloud Build y despliega los 4 servicios en Cloud Run (entorno unico). Sin Docker local.
set -euo pipefail
set -a
. ./.env
set +a
PROJECT="$GCP_PROJECT_ID"
REGION="${GCP_REGION:-us-central1}"
IMAGE="${REGION}-docker.pkg.dev/${PROJECT}/lockus/lockus:latest"
gcloud builds submit --project "$PROJECT" --tag "$IMAGE" .
for svc in platform-api integration-ingress event-worker messaging-worker; do
  pool="$(python -c "import json; print(json.load(open('infra/connection_budget.json'))['services']['$svc']['pool_size_max'])")"
  maxi="$(python -c "import json; print(json.load(open('infra/connection_budget.json'))['services']['$svc']['max_instances'])")"
  conc="$(python -c "import json; print(json.load(open('infra/connection_budget.json'))['services']['$svc']['concurrency'])")"
  gcloud run deploy "lockus-$svc" --project "$PROJECT" --region "$REGION" --image "$IMAGE" \
    --max-instances "$maxi" --concurrency "$conc" --no-allow-unauthenticated \
    --add-cloudsql-instances "$CLOUDSQL_INSTANCE_CONNECTION_NAME" \
    --set-env-vars "ENVIRONMENT=cloud,LOCKUS_SERVICE=$svc,DB_USER=lockus_app,DB_NAME=lockus,CLOUDSQL_INSTANCE_CONNECTION_NAME=$CLOUDSQL_INSTANCE_CONNECTION_NAME,COOKIE_SECURE=true,INTERNAL_AUTH_MODE=oidc,DB_POOL_SIZE_MAX=$pool" \
    --set-secrets "DB_PASSWORD=lockus-db-password:latest" --quiet
done
