#!/usr/bin/env bash
# Llama a los 4 servicios desplegados (Cloud Run privado) con un identity token de gcloud y comprueba /healthz.
# Con el argumento `panel` comprueba ademas que platform-api sirve el panel construido en /clientes.
set -euo pipefail
set -a
. ./.env
set +a
REGION="${GCP_REGION:-us-central1}"
token="$(gcloud auth print-identity-token)"
url_of() {
  gcloud run services describe "lockus-$1" --project "$GCP_PROJECT_ID" --region "$REGION" --format "value(status.url)"
}
for svc in platform-api integration-ingress event-worker messaging-worker; do
  url="$(url_of "$svc")"
  # Cloud Run reserva /healthz; usamos /health para llegar al contenedor.
  body="$(curl -fsS -H "Authorization: Bearer $token" "$url/health")"
  echo "$body" | grep -q "\"service\":\"$svc\""
done
if [ "${1:-}" = "panel" ]; then
  url="$(url_of platform-api)"
  curl -fsS -H "Authorization: Bearer $token" "$url/clientes" | grep -qi '<div id="root"'
fi
