# Lockus Platform — instrucciones para agentes

Plataforma multi-tenant (JOIN DATA SOLUTIONS → LOCKUS): Wialon → reglas → WhatsApp → agente IA de solo lectura, con panel web.

## Commands

| Task | Command |
|---|---|
| Install | `uv sync` · `pnpm install` |
| BD unica (Cloud SQL via proxy) | `bash scripts/proxy_up.sh` |
| Desplegar y probar (entorno unico) | `bash scripts/deploy.sh` · `bash scripts/smoke_cloud.sh` |
| API dev | `uv run lockus serve --service platform-api --port 8000` |
| Panel dev | `pnpm web:dev` |
| Typecheck | `uv run mypy src` · `pnpm web:typecheck` |
| Lint | `uv run ruff check .` · `uv run ruff format --check .` · `pnpm web:lint` |
| Tests | `uv run pytest` · `pnpm web:test` · E2E `pnpm web:e2e` |
| Migrar | `uv run alembic upgrade head` · `uv run alembic check` |

Gate: ruff + mypy + `uv run pytest` y, desde el paso 13, `pnpm web:lint && pnpm web:typecheck && pnpm web:test` (la mitad del panel aplica desde el paso 13).

## Non-negotiable

1. Nunca commitear ni leer secretos: `.env` y `credential_whatsapp.env` estan prohibidos.
2. Sin consentimiento `opt_in` vigente no se encola ningun mensaje.
3. La IA solo lee; `authorize_unit_access` es deny-by-default; no se escribe en Wialon.
4. El esquema solo cambia con migraciones Alembic nuevas; `audit_log` es append-only.
5. Ningun ID de modelo ni tarifa en codigo (configuracion y `rate_cards`).
6. No marcar nada como hecho con un comando de verificacion fallando.

Arquitectura completa, capas, tokens de diseno y reglas por area: ver `CLAUDE.md` en este directorio.
