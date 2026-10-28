#!/usr/bin/env bash
# Enciende la instancia Cloud SQL (tarda unos minutos).
set -euo pipefail
set -a
. ./.env
set +a
gcloud sql instances patch "$DB_INSTANCE" --project "$GCP_PROJECT_ID" --activation-policy=ALWAYS --quiet
