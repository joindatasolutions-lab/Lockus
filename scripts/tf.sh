#!/usr/bin/env bash
# Envoltura de terraform (binario en ./tools/bin) para infra/terraform. Carga .env y exporta TF_VAR_*.
set -euo pipefail
test -f .env && { set -a; . ./.env; set +a; }
export TF_VAR_project_id="${GCP_PROJECT_ID:-unset-project}"
export TF_VAR_region="${GCP_REGION:-us-central1}"
TF="./tools/bin/terraform.exe -chdir=infra/terraform"
case "${1:-}" in
  init) $TF init -input=false ;;
  validate) $TF validate ;;
  fmt) $TF fmt -check -recursive ;;
  plan) $TF plan -input=false ;;
  apply)
    $TF apply -input=false -auto-approve
    name="$($TF output -raw cloudsql_instance_connection_name)"
    sed -i "s|^CLOUDSQL_INSTANCE_CONNECTION_NAME=.*|CLOUDSQL_INSTANCE_CONNECTION_NAME=${name}|" .env
    ;;
  output) $TF output ;;
  *) echo "uso: bash scripts/tf.sh init|validate|fmt|plan|apply|output" >&2; exit 2 ;;
esac
