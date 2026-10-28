#!/usr/bin/env bash
# ADVERTENCIA: apagar la UNICA base de datos deja TODO el sistema caido (API, webhooks, workers). Usar solo antes del lanzamiento.
# Apaga el computo de la instancia Cloud SQL (el almacenamiento y la IP publica SIGUEN cobrando).
set -euo pipefail
set -a
. ./.env
set +a
gcloud sql instances patch "$DB_INSTANCE" --project "$GCP_PROJECT_ID" --activation-policy=NEVER --quiet
