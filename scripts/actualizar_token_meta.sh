#!/usr/bin/env bash
# Reemplaza SOLO el token de acceso de Meta en Secret Manager (nueva version) y reinicia los servicios.
# Lo ejecuta UNA PERSONA: el token se pide por teclado (sin mostrarlo) y nunca pasa por una herramienta de IA.
# No toca los otros secretos de Meta (a diferencia de cargar_secretos_meta.sh, que los reescribe desde el archivo).
# Uso: bash scripts/actualizar_token_meta.sh
set -euo pipefail
set -a
. ./.env
set +a
: "${GCP_PROJECT_ID:?defina GCP_PROJECT_ID en .env}"
read -r -s -p "Pegue el token de acceso de Meta (no se mostrara) y pulse Enter: " TOKEN
echo
[ -n "$TOKEN" ] || { echo "El token esta vacio."; exit 1; }
printf %s "$TOKEN" | gcloud secrets versions add lockus-meta-access-token --project "$GCP_PROJECT_ID" --data-file=- > /dev/null
unset TOKEN
echo "actualizado: lockus-meta-access-token (nueva version)"
bash scripts/activar_meta.sh
