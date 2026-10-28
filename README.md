# Lockus Platform

Plataforma multi-tenant de JOIN DATA SOLUTIONS para LOCKUS: eventos GPS de Wialon → reglas → WhatsApp → agente de IA de solo lectura.

## Arranque rapido

```bash
uv sync && pnpm install
cp .env.example .env
uv run lockus --version
powershell.exe -NoProfile -File scripts/test.ps1
```

El gate de Python inicia PostgreSQL temporal local, inyecta `TEST_DATABASE_URL`, ejecuta Ruff, mypy y pytest y elimina el cluster al terminar. No necesita Cloud SQL.

Las herramientas (`terraform`, `cloud-sql-proxy`) se descargan con `bash scripts/tools_install.sh` a `./tools/bin`. No hay Docker: la imagen la construye Cloud Build. Convenciones y comandos completos en `CLAUDE.md`.

## Aviso: credential_whatsapp.env

`credential_whatsapp.env` puede contener credenciales de Meta. Esta ignorado por git: no lo leas, no lo imprimas, no lo copies ni lo commitees. Pasa esos valores a Secret Manager o a un `.env` local no versionado y rotalos si alguna vez se compartieron.
