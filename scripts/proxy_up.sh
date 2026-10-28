#!/usr/bin/env bash
# Arranca Cloud SQL Auth Proxy (instancia unica `lockus-db`) en 127.0.0.1:54329 (segundo plano) y espera el puerto. Idempotente.
# Requiere: gcloud auth login + gcloud auth application-default login, CLOUDSQL_INSTANCE_CONNECTION_NAME y GCP_PROJECT_ID en .env.
set -euo pipefail
test -f .env || cp .env.example .env
set -a
. ./.env
set +a
: "${CLOUDSQL_INSTANCE_CONNECTION_NAME:?defina CLOUDSQL_INSTANCE_CONNECTION_NAME en .env (bash scripts/tf.sh output)}"
: "${GCP_PROJECT_ID:?defina GCP_PROJECT_ID en .env}"
PORT=54329
port_open() { (echo > "/dev/tcp/127.0.0.1/$PORT") > /dev/null 2>&1; }
if ! port_open; then
  mkdir -p tools/run
  ./tools/bin/cloud-sql-proxy.exe --address 127.0.0.1 --port "$PORT" "$CLOUDSQL_INSTANCE_CONNECTION_NAME" > tools/run/proxy.log 2>&1 &
  echo $! > tools/run/proxy.pid
  for _ in $(seq 1 30); do
    if port_open; then break; fi
    sleep 1
  done
fi
port_open
if grep -q "CHANGE_ME" .env; then
  pw="$(gcloud secrets versions access latest --secret=lockus-db-password --project "$GCP_PROJECT_ID")"
  sed -i "s/CHANGE_ME/${pw}/g" .env
fi
