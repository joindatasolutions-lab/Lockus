---
name: add-alembic-partition
description: Agrega o revisa tablas particionadas por mes (`gps_events`, `outbound_messages`) y las particiones futuras en Lockus. Usar cuando se pida "particionar una tabla", "crear particiones", "falta la particion del mes" o cuando una insercion falle por no tener particion.
---

# Particiones mensuales

## When to use
Tablas de alto volumen con retencion por mes. Alembic NO autogenera particiones: se escriben a mano.

## Steps
1. Crea la revision vacia: `uv run alembic revision -m "partition <tabla>"` (la herramienta nombra el archivo).
2. En ESA revision: `CREATE TABLE <tabla> (...) PARTITION BY RANGE (<columna_fecha>)`. La PK y todo UNIQUE deben incluir la columna de particion.
3. Llama a `ensure_partitions(session, months_ahead=3, tables=PARTITIONED_TABLES)` de `lockus.db.partitions` desde la revision para el mes actual −1 y +3.
4. Las referencias HACIA una tabla particionada son columnas `uuid` sin FK (documentado en §4); las FK que SALEN de la particionada hacia tablas normales si se declaran.
5. Registra la tabla en `lockus.db.partitions.PARTITIONED_TABLES` para que `lockus ensure-partitions` y la retencion la conozcan.
6. Actualiza `include_object` de `migrations/env.py` si la nueva tabla necesita excepciones.

## Verify
```bash
uv run alembic upgrade head                              # expect: exit 0
uv run lockus ensure-partitions --months-ahead 3         # expect: exit 0, y una segunda ejecucion tambien
uv run alembic check                                     # expect: exit 0
```

## Do not
- No crees una particion DEFAULT: una fila fuera de rango debe fallar a la vista (DLQ), no esconderse.
- No uses fechas fijas en pruebas sin llamar antes a `ensure_partitions` para ese mes.
