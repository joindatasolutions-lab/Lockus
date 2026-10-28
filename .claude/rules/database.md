---
description: Convenciones de esquema, migraciones y acceso a datos
paths:
  - "src/lockus/db/**"
  - "migrations/**"
---

# Base de datos

- Alembic es la unica fuente del esquema. Nada de `create_all`. Nunca edites una revision ya aplicada: crea otra.
- Toda tabla de negocio tiene `tenant_id uuid NOT NULL` y `UNIQUE (tenant_id, id)`; las relaciones usan FK compuestas `(tenant_id, id)`.
- Tablas inmutables (`audit_log`, `consent_records`, `usage_events`, `ai_tool_executions`): trigger agregado A MANO en la revision (el autogenerate no emite triggers) que bloquea UPDATE/DELETE (SQLSTATE 23001). La purga solo con `SET LOCAL lockus.allow_purge = 'on'` y nunca sobre `audit_log`.
- Ids: `uuid` generado en Python con `uuid.uuid7()`; el default del servidor es `uuidv7()`.
- Fechas: `timestamptz` siempre, en UTC. Dinero: `numeric(14,6)` en USD; nunca `float`.
- Tablas particionadas (`gps_events`, `outbound_messages`): la PK incluye la columna de particion; las referencias hacia ellas son `uuid` sin FK. Usa el skill `add-alembic-partition`.
- Capas: `db/` solo importa `core` (excepcion: el decorador `@sweep` de `queue.sweeps` en `db/sweeps.py`).
- Cola: `FOR UPDATE SKIP LOCKED` con `locked_until`; nunca mantener una transaccion abierta durante una llamada de red.
- Pool: `pool_size = DB_POOL_SIZE_MAX`, `max_overflow = 0`. Cambiar `max_instances`/`pool_size_max` solo editando `infra/connection_budget.json` y pasando `tests/db/test_connection_budget.py`.
- Constraints con nombre (convencion de nombres en `db/base.py`). Listados grandes con paginacion por cursor `(created_at, id)`.
