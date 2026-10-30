#!/usr/bin/env bash
# Carga las credenciales de Wialon a Secret Manager desde un archivo .env de tu equipo.
# Lo ejecuta UNA PERSONA: los valores nunca se imprimen ni pasan por una herramienta de IA.
#
# Uso: bash scripts/cargar_secretos_wialon.sh <archivo.env> <CLAVE_DEL_TOKEN> <CLAVE_DE_LA_URL_BASE>
#   <archivo.env>            ruta del archivo que contiene el token y la URL de Wialon
#   <CLAVE_DEL_TOKEN>        nombre de la variable con el token de la API (p. ej. WIALON_TOKEN)
#   <CLAVE_DE_LA_URL_BASE>   nombre de la variable con la URL base (p. ej. WIALON_BASE_URL) o, si empieza
#                            con http, la URL misma (no es un secreto)
#
# Crea o actualiza estos secretos y da acceso a la cuenta de servicio de Cloud Run:
#   lockus-wialon-token, lockus-wialon-base-url y lockus-wialon-webhook-key.
# La clave del webhook se GENERA aqui (no se sobrescribe si ya existe) y no se imprime; para leerla
# y ponerla en Wialon:  gcloud secrets versions access latest --secret lockus-wialon-webhook-key
set -euo pipefail
ARCHIVO="${1:?uso: bash scripts/cargar_secretos_wialon.sh <archivo.env> <CLAVE_DEL_TOKEN> <CLAVE_DE_LA_URL_BASE>}"
CLAVE_TOKEN="${2:?indique el nombre de la variable del token}"
CLAVE_URL="${3:?indique el nombre de la variable de la URL base}"
test -f "$ARCHIVO" || { echo "No existe el archivo: $ARCHIVO"; exit 1; }
set -a
. ./.env
set +a
: "${GCP_PROJECT_ID:?defina GCP_PROJECT_ID en .env}"

# Lee el valor de una clave sin imprimirlo (quita comillas y CR de Windows).
valor() {
  local v
  v="$(grep -E "^[[:space:]]*(export[[:space:]]+)?$1=" "$ARCHIVO" | tail -n 1 | cut -d= -f2- | tr -d '\r')"
  v="${v#\"}"; v="${v%\"}"; v="${v#\'}"; v="${v%\'}"
  printf '%s' "$v"
}

# Valida que esten las 2 claves (solo muestra NOMBRES de claves, nunca valores).
faltan=()
[ -n "$(valor "$CLAVE_TOKEN")" ] || faltan+=("$CLAVE_TOKEN")
case "$CLAVE_URL" in
  http://*|https://*) URL_BASE="$CLAVE_URL" ;;
  *) URL_BASE="$(valor "$CLAVE_URL")"; [ -n "$URL_BASE" ] || faltan+=("$CLAVE_URL") ;;
esac
if [ "${#faltan[@]}" -gt 0 ]; then
  echo "Faltan o estan vacias en $ARCHIVO: ${faltan[*]}"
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

valor "$CLAVE_TOKEN" | subir lockus-wialon-token
printf %s "$URL_BASE" | subir lockus-wialon-base-url
if gcloud secrets describe lockus-wialon-webhook-key --project "$GCP_PROJECT_ID" > /dev/null 2>&1; then
  echo "ya existe: lockus-wialon-webhook-key (no se sobrescribe)"
else
  uv run python -c "import secrets; print(secrets.token_urlsafe(32), end='')" | subir lockus-wialon-webhook-key
fi

for secreto in lockus-wialon-token lockus-wialon-base-url lockus-wialon-webhook-key; do
  gcloud secrets add-iam-policy-binding "$secreto" --project "$GCP_PROJECT_ID" \
    --member="$CUENTA" --role="roles/secretmanager.secretAccessor" > /dev/null
  echo "acceso concedido: $secreto"
done
echo "Listo. Siguiente: bash scripts/activar_wialon.sh"
