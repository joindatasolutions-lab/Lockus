---
name: add-migration
description: Crea una migracion Alembic nueva para un cambio de esquema de Lockus (tabla, columna, indice, trigger). Usar cuando el usuario pida "agregar una tabla", "cambiar el esquema", "nueva migracion" o cuando un modelo en src/lockus/db/models cambie.
---

# Agregar una migracion

## When to use
Cada cambio de esquema. Alembic es la unica fuente del esquema: nunca `create_all`, nunca SQL suelto contra la BD.

## Steps
1. Edita o crea el modelo en `src/lockus/db/models/` (tipos `Mapped[...]`, `tenant_id` en tablas de negocio, FK compuestas `(tenant_id, id)`, CHECKs con nombre).
2. Levanta el proxy a la BD: `bash scripts/proxy_up.sh`.
3. Genera la revision con la herramienta (ella pone el nombre del archivo; no lo inventes): `uv run alembic revision --autogenerate -m "describe el cambio"`.
4. Edita SOLO la revision recien creada: triggers, extensiones, particiones, EXCLUDE y partial indexes que el autogenerate no emite. El hook de `alembic.ini` la pasa por ruff.
5. Aplica dos veces: `uv run alembic upgrade head` (la segunda no debe cambiar nada).
6. Comprueba que no hay deriva: `uv run alembic check`.
7. Añade o actualiza la prueba de esquema en `tests/db/` o en la carpeta del dominio.

## Verify
```bash
uv run alembic upgrade head   # expect: exit 0
uv run alembic check          # expect: exit 0 (sin deriva)
uv run pytest                 # expect: exit 0
```

## Do not
- No edites una revision ya aplicada o commiteada: crea otra.
- No pongas datos de negocio en migraciones (las tarifas se siembran con `lockus seed-reference`).
- No olvides los triggers append-only en tablas inmutables (`audit_log`, `consent_records`, `usage_events`, `ai_tool_executions`); se agregan a mano en la revision.
