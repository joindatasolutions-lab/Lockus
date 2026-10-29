#!/usr/bin/env bash
# Hace PUBLICO (accesible desde internet) el servicio lockus-integration-ingress, para que Meta
# (/webhooks/meta) y Wialon (/webhooks/wialon/{id}?k=...) puedan llamarlo. Los otros 3 servicios
# siguen privados. La proteccion pasa a ser la firma HMAC de Meta y la clave `k` de Wialon.
# Aviso: la clave `k` viaja en la URL y los registros de peticion de Cloud Run guardan la URL completa;
# trate esa clave como rotable. Lo ejecuta UNA PERSONA y pide confirmacion escrita.
# Uso: bash scripts/publicar_ingress.sh
set -euo pipefail
set -a
. ./.env
set +a
: "${GCP_PROJECT_ID:?defina GCP_PROJECT_ID en .env}"
REGION="${GCP_REGION:-us-central1}"
echo "Esto expone lockus-integration-ingress a internet en el proyecto $GCP_PROJECT_ID."
read -r -p "Escriba PUBLICAR para continuar: " respuesta
[ "$respuesta" = "PUBLICAR" ] || { echo "Cancelado."; exit 1; }
gcloud run services add-iam-policy-binding lockus-integration-ingress \
  --project "$GCP_PROJECT_ID" --region "$REGION" \
  --member="allUsers" --role="roles/run.invoker" > /dev/null
URL="$(gcloud run services describe lockus-integration-ingress --project "$GCP_PROJECT_ID" --region "$REGION" --format 'value(status.url)')"
echo "Publicado: $URL"
echo "Webhook de Meta:   $URL/webhooks/meta"
echo "Webhook de Wialon: $URL/webhooks/wialon/<id-integracion>?k=<clave>"
echo "Para revertir: gcloud run services remove-iam-policy-binding lockus-integration-ingress --member=allUsers --role=roles/run.invoker --project $GCP_PROJECT_ID --region $REGION"
