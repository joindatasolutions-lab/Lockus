#!/usr/bin/env bash
# Carga la clave de API de OpenAI y el nombre del modelo a Secret Manager.
# Lo ejecuta UNA PERSONA: la clave se pide por teclado (sin mostrarla) y nunca pasa por una herramienta de IA.
# Uso: bash scripts/cargar_secretos_openai.sh <nombre-del-modelo>
#   p. ej.: bash scripts/cargar_secretos_openai.sh gpt-6.1-terra   (use un modelo que su cuenta tenga)
# Pegue la clave UNA sola vez; el script quita los codigos de control del pegado y rechaza claves duplicadas.
set -euo pipefail
MODELO="${1:?uso: bash scripts/cargar_secretos_openai.sh <nombre-del-modelo>}"
set -a
. ./.env
set +a
: "${GCP_PROJECT_ID:?defina GCP_PROJECT_ID en .env}"
read -r -s -p "Pegue su clave de API de OpenAI (no se mostrara) y pulse Enter: " CLAVE
echo
[ -n "$CLAVE" ] || { echo "La clave esta vacia."; exit 1; }
# Quita caracteres de control, marcadores de pegado ([200~ / [201~) y espacios.
CLAVE="$(printf %s "$CLAVE" | tr -d '[:cntrl:]' | sed -e 's/\[20[01]~//g' -e 's/[[:space:]]//g')"
# Debe ser UNA sola clave: empieza por sk-, solo letras/numeros/-/_ y "sk-" aparece una vez.
if ! printf %s "$CLAVE" | grep -Eq '^sk-[A-Za-z0-9_-]{20,400}$' || [ "$(printf %s "$CLAVE" | grep -o 'sk-' | wc -l)" -ne 1 ]; then
  echo "La clave no tiene el formato esperado (longitud: ${#CLAVE}). Una clave de OpenAI empieza por sk- y se pega UNA sola vez."
  exit 1
fi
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
