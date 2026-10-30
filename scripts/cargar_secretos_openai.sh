#!/usr/bin/env bash
# Carga la clave de API de OpenAI y el nombre del modelo a Secret Manager.
# Lo ejecuta UNA PERSONA: la clave se pide por teclado (sin mostrarla) y nunca pasa por una herramienta de IA.
# Uso: bash scripts/cargar_secretos_openai.sh <nombre-del-modelo>
#   p. ej.: bash scripts/cargar_secretos_openai.sh gpt-6.1-terra   (use un modelo que su cuenta tenga)
set -euo pipefail
MODELO="${1:?uso: bash scripts/cargar_secretos_openai.sh <nombre-del-modelo>}"
set -a
. ./.env
set +a
: "${GCP_PROJECT_ID:?defina GCP_PROJECT_ID en .env}"
read -r -s -p "Pegue su clave de API de OpenAI (no se mostrara) y pulse Enter: " CLAVE
echo
[ -n "$CLAVE" ] || { echo "La clave esta vacia."; exit 1; }
NUMERO="$(gcloud projects describe "$GCP_PROJECT_ID" --format='value(projectNumber)')"
CUENTA="serviceAccount:${NUMERO}-compute@developer.gserviceaccount.com"

subir() { # subir <nombre-del-secreto> (el valor llega por stdin)
  local secreto="$1"
  if gcloud secrets describe "$secreto" --project "$GCP_PROJECT_ID" > /dev/null 2>&1; then
    gcloud secrets versions add "$secreto" --project "$GCP_PROJECT_ID" --data-file=- > /dev/null
    echo "actualizado: $secreto (nueva version)"
  else
    gcloud secrets create "$secreto" --project "$GCP_PROJECT_ID" \
      --replication-policy=automatic --data-file=- > /dev/null
    echo "creado: $secreto"
  fi
}
printf %s "$CLAVE" | subir lockus-openai-api-key
printf %s "$MODELO" | subir lockus-openai-model
unset CLAVE
for secreto in lockus-openai-api-key lockus-openai-model; do
  gcloud secrets add-iam-policy-binding "$secreto" --project "$GCP_PROJECT_ID" \
    --member="$CUENTA" --role="roles/secretmanager.secretAccessor" > /dev/null
  echo "acceso concedido: $secreto"
done
echo "Listo. Siguiente: bash scripts/activar_openai.sh"
