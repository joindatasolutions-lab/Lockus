#!/usr/bin/env bash
# Descarga terraform y cloud-sql-proxy a ./tools/bin (sin admin). Idempotente: sale 0 si ya estan.
# Versiones: terraform 1.17.0 (zip + checksum SHA256 oficial); cloud-sql-proxy v2.26.3.
set -euo pipefail
TF_VERSION="1.17.0"
PROXY_VERSION="v2.26.3"
BIN="tools/bin"
mkdir -p "$BIN" tools/tmp
if [ ! -f "$BIN/terraform.exe" ]; then
  base="https://releases.hashicorp.com/terraform/${TF_VERSION}"
  zip="terraform_${TF_VERSION}_windows_amd64.zip"
  curl -fsSL -o "tools/tmp/$zip" "$base/$zip"
  curl -fsSL -o "tools/tmp/SHA256SUMS" "$base/terraform_${TF_VERSION}_SHA256SUMS"
  expected="$(awk -v f="$zip" '$2 == f { print $1 }' tools/tmp/SHA256SUMS)"
  actual="$(sha256sum "tools/tmp/$zip" | awk '{ print $1 }')"
  test -n "$expected"
  test "$expected" = "$actual"
  python -m zipfile -e "tools/tmp/$zip" "$BIN"
fi
if [ ! -f "$BIN/cloud-sql-proxy.exe" ]; then
  url="https://storage.googleapis.com/cloud-sql-connectors/cloud-sql-proxy/${PROXY_VERSION}/cloud-sql-proxy.x64.exe"
  curl -fsSL -o "$BIN/cloud-sql-proxy.exe" "$url"
fi
