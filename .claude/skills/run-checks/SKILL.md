---
name: run-checks
description: Ejecuta el gate completo de Lockus (backend, panel y migraciones) y diagnostica la primera falla. Usar cuando el usuario diga "corre las pruebas", "verifica", "gate", "antes de commitear" o al terminar una tarea.
---

# Ejecutar el gate

## When to use
Antes de marcar cualquier tarea como hecha y antes de cada checkpoint.

## Steps
1. `bash scripts/proxy_up.sh` (las pruebas usan la base `lockus_test` de la instancia Cloud SQL unica via proxy).
2. Ejecuta en orden y detente en la primera falla: ruff, format, mypy, pytest, lint del panel, typecheck del panel, pruebas del panel.
3. Si falla `ruff format --check`: `uv run ruff format .` y repite.
4. Si falla por `ModuleNotFoundError: lockus`: ejecuta `uv sync` (el paquete se instala editable).
5. Si falla una prueba de BD: revisa `tools/run/proxy.log` y `gcloud auth application-default print-access-token`; la base es `lockus_test`, nunca `lockus` (datos reales de la aplicacion).

## Verify
```bash
uv run ruff check . && uv run ruff format --check . && uv run mypy src   # expect: exit 0
uv run pytest                                                             # expect: exit 0, 0 failed
pnpm web:lint && pnpm web:typecheck && pnpm web:test                      # expect: exit 0 (la mitad del panel aplica desde el paso 13)
```

## Do not
- No edites los comandos `verify` de `tasks.json` para que pasen.
- No uses `--no-verify`, `pytest -k` ni marcas `skip`/`xfail` para esquivar una falla.
