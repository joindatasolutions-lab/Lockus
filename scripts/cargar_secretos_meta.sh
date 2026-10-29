#!/usr/bin/env bash
# Carga las credenciales de Meta (WhatsApp Cloud API) desde credential_whatsapp.env a Secret Manager.
# Lo ejecuta UNA PERSONA: los valores nunca se imprimen ni pasan por una herramienta de IA.
# Uso: bash scripts/cargar_secretos_meta.sh
# Requiere: gcloud auth login, GCP_PROJECT_ID en .env y credential_whatsapp.env con estas claves:
#   META_PHONE_NUMBER_ID  META_ACCESS_TOKEN  META_APP_SECRET  META_WEBHOOK_VERIFY_TOKEN
set -euo pipefail
ARCHIVO="credential_whatsapp.env"
test -f "$ARCHIVO" || { echo "No existe $ARCHIVO en la raiz del proyecto."; exit 1; }
set -a
. ./.env
set +a
: "${GCP_PROJECT_ID:?defina GCP_PROJECT_ID en .env}"

# Lee el valor de una clave sin imprimirlo (quita comillas y CR de Windows).
valor() {
  local v
  v="$(grep -E "^[[:space:]]*$1=" "$ARCHIVO" | tail -n 1 | cut -d= -f2- | tr -d '\r')"
  v="${v#\"}"; v="${v%\"}"; v="${v#\'}"; v="${v%\'}"
  printf '%s' "$v"
}

# Valida que esten las 4 claves (solo muestra NOMBRES de claves, nunca valores).
faltan=()
for clave in META_PHONE_NUMBER_ID META_ACCESS_TOKEN META_APP_SECRET META_WEBHOOK_VERIFY_TOKEN; do
  [ -n "$(valor "$clave")" ] || faltan+=("$clave")
done
if [ "${#faltan[@]}" -gt 0 ]; then
  echo "Faltan o estan vacias en $ARCHIVO: ${faltan[*]}"
  exit 1
fi

subir() { # subir <nombre-del-secreto> <clave-en-el-archivo>
  local secreto="$1" clave="$2"
  if gcloud secrets describe "$secreto" --project "$GCP_PROJECT_ID" > /dev/null 2>&1; then
    valor "$clave" | gcloud secrets versions add "$secreto" --project "$GCP_PROJECT_ID" --data-file=- > /dev/null
    echo "actualizado: $secreto (nueva version)"
  else
    valor "$clave" | gcloud secrets create "$secreto" --project "$GCP_PROJECT_ID" \
      --replication-policy=automatic --data-file=- > /dev/null
    echo "creado: $secreto"
  fi
}

subir lockus-meta-phone-number-id META_PHONE_NUMBER_ID
subir lockus-meta-access-token META_ACCESS_TOKEN
subir lockus-meta-app-secret META_APP_SECRET
subir lockus-meta-webhook-verify-token META_WEBHOOK_VERIFY_TOKEN
echo "Listo. Ahora activa Meta con: bash scripts/activar_meta.sh (cuando el paso 11 este desplegado)."
