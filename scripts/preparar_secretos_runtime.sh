#!/usr/bin/env bash
# Crea en Secret Manager los secretos de runtime que necesita el codigo desplegado y concede
# acceso a la cuenta de servicio de Cloud Run. Lo ejecuta UNA PERSONA; ningun valor se imprime.
#   - lockus-password-encryption-key : clave Fernet generada aqui (no se sobrescribe si ya existe)
#   - acceso (secretAccessor) a lockus-password-encryption-key y a los secretos lockus-meta-*
#     que existan (los crea scripts/cargar_secretos_meta.sh)
# Uso: bash scripts/preparar_secretos_runtime.sh   y despues: bash scripts/deploy.sh
set -euo pipefail
set -a
. ./.env
set +a
: "${GCP_PROJECT_ID:?defina GCP_PROJECT_ID en .env}"
NUMERO="$(gcloud projects describe "$GCP_PROJECT_ID" --format='value(projectNumber)')"
CUENTA="serviceAccount:${NUMERO}-compute@developer.gserviceaccount.com"

CLAVE=lockus-password-encryption-key
if gcloud secrets describe "$CLAVE" --project "$GCP_PROJECT_ID" > /dev/null 2>&1; then
  echo "ya existe: $CLAVE (no se sobrescribe)"
else
  uv run python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode(), end='')" \
    | gcloud secrets create "$CLAVE" --project "$GCP_PROJECT_ID" --replication-policy=automatic --data-file=- > /dev/null
  echo "creado: $CLAVE"
fi

for secreto in "$CLAVE" lockus-meta-phone-number-id lockus-meta-access-token lockus-meta-app-secret lockus-meta-webhook-verify-token; do
  if gcloud secrets describe "$secreto" --project "$GCP_PROJECT_ID" > /dev/null 2>&1; then
    gcloud secrets add-iam-policy-binding "$secreto" --project "$GCP_PROJECT_ID" \
      --member="$CUENTA" --role="roles/secretmanager.secretAccessor" > /dev/null
    echo "acceso concedido: $secreto"
  fi
done
echo "Listo. Ahora: bash scripts/deploy.sh && bash scripts/smoke_cloud.sh"
