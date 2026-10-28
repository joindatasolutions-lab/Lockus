#!/usr/bin/env bash
# Detiene el proxy local. Idempotente: sale 0 aunque no este corriendo.
set -euo pipefail
if [ -f tools/run/proxy.pid ]; then
  kill "$(cat tools/run/proxy.pid)" 2> /dev/null || true
  rm -f tools/run/proxy.pid
fi
powershell.exe -NoProfile -Command "Get-Process cloud-sql-proxy -ErrorAction SilentlyContinue | Stop-Process -Force" || true
