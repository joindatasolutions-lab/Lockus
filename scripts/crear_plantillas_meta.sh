#!/usr/bin/env bash
# Crea o consulta en Meta las plantillas de notificaciones del lote 1.
# Lo ejecuta UNA PERSONA: el token se lee de Secret Manager con tu sesion de gcloud y nunca se imprime.
# Uso:
#   bash scripts/crear_plantillas_meta.sh             # prueba: muestra los textos, no envia nada
#   bash scripts/crear_plantillas_meta.sh --enviar    # crea las plantillas en Meta
#   bash scripts/crear_plantillas_meta.sh --estado    # consulta si Meta las aprobo
#   bash scripts/crear_plantillas_meta.sh --enviar --solo aviso_entrada_geocerca_v2 --solo aviso_salida_geocerca_v2
#                                                    # solo las plantillas indicadas (v2 con geocerca)
# Necesita el ID de la cuenta de WhatsApp Business (WABA, solo digitos; no es secreto): se pide por teclado
# o se toma de META_WABA_ID. El token debe tener el permiso whatsapp_business_management.
set -euo pipefail
set -a
. ./.env
set +a
: "${GCP_PROJECT_ID:?defina GCP_PROJECT_ID en .env}"

MODE=""
for arg in "$@"; do
  case "$arg" in --enviar | --estado) MODE="$arg" ;; esac
done
if [ -n "$MODE" ]; then
  if [ -z "${META_WABA_ID:-}" ]; then
    read -r -p "ID de la cuenta de WhatsApp Business (WABA, solo digitos): " META_WABA_ID
  fi
  META_ACCESS_TOKEN="$(gcloud secrets versions access latest --secret lockus-meta-access-token --project "$GCP_PROJECT_ID")"
  export META_WABA_ID META_ACCESS_TOKEN
fi
uv run python -I scripts/crear_plantillas_meta.py "$@"
