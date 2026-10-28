#!/usr/bin/env bash
# Comprueba la unica BD de aplicacion mediante una transaccion de solo lectura.
set -euo pipefail
set -a
. ./.env
set +a
: "${DATABASE_URL:?configure DATABASE_URL usando scripts/proxy_up.sh}"
./.venv/Scripts/python.exe - <<'PY'
import os

import psycopg

try:
    with psycopg.connect(
        os.environ["DATABASE_URL"].replace("postgresql+psycopg://", "postgresql://"),
        connect_timeout=10,
        options="-c default_transaction_read_only=on",
    ) as conn:
        row = conn.execute(
            "SELECT current_database(), current_setting('server_version_num')::int, "
            "current_setting('transaction_read_only')"
        ).fetchone()
except psycopg.Error:
    raise SystemExit("No se pudo conectar a la BD de aplicacion mediante el proxy.") from None
if row is None or row[0] != "lockus" or row[1] < 180000 or row[2] != "on":
    raise SystemExit("La BD no cumple nombre, version PostgreSQL 18 o modo de solo lectura.")
print("Cloud SQL OK: base=lockus, PostgreSQL>=18, transaccion=solo lectura")
PY
