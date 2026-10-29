"""Creacion idempotente de particiones mensuales sin particion por defecto."""

from collections.abc import Iterable
from datetime import UTC, date, datetime

from sqlalchemy import Connection, text
from sqlalchemy.orm import Session

PARTITIONED_TABLES = ("eventos_gps", "mensajes_salientes")


def _month(base: date, offset: int) -> date:
    month = base.year * 12 + base.month - 1 + offset
    return date(month // 12, month % 12 + 1, 1)


def ensure_partitions(
    session: Session, months_ahead: int = 3, tables: Iterable[str] = PARTITIONED_TABLES
) -> int:
    if months_ahead < 0:
        raise ValueError("months_ahead must be nonnegative")
    selected = tuple(tables)
    if any(table not in PARTITIONED_TABLES for table in selected):
        raise ValueError("Unknown partitioned table")
    today = datetime.now(UTC).date()
    count = 0
    for table in selected:
        for offset in range(-1, months_ahead + 1):
            start = _month(today, offset)
            end = _month(today, offset + 1)
            name = f"{table}_{start.year:04d}_{start.month:02d}"
            # Identificadores proceden exclusivamente de la lista fija y fechas internas.
            session.execute(
                text(
                    f'CREATE TABLE IF NOT EXISTS "{name}" PARTITION OF "{table}" '
                    f"FOR VALUES FROM ('{start.isoformat()}') TO ('{end.isoformat()}')"
                )
            )
            _name_partition_indexes(session, name)
            count += 1
    return count


def _name_partition_indexes(session: Session, name: str) -> None:
    """Renombra los indices que PostgreSQL genera al crear la particion."""
    rows = session.execute(
        text(
            "SELECT i.relname, x.indisprimary, x.indisunique "
            "FROM pg_index x JOIN pg_class i ON i.oid=x.indexrelid "
            "WHERE x.indrelid=to_regclass(:name) ORDER BY i.oid"
        ),
        {"name": name},
    ).all()
    preparer = session.get_bind().dialect.identifier_preparer
    unique_count = 0
    index_count = 0
    for old, primary, unique in rows:
        if primary:
            new = f"cp_{name}"
            if old != new:
                session.execute(
                    text(
                        f"ALTER TABLE {preparer.quote(name)} RENAME CONSTRAINT "
                        f"{preparer.quote(old)} TO {preparer.quote(new)}"
                    )
                )
        else:
            if unique:
                unique_count += 1
                new = f"un_{name}_{unique_count}"
            else:
                index_count += 1
                new = f"idx_{name}_{index_count}"
            if old != new:
                session.execute(
                    text(f"ALTER INDEX {preparer.quote(old)} RENAME TO {preparer.quote(new)}")
                )


def missing_next_month(connection: Connection) -> bool:
    """Solo exige particiones de tablas padre ya existentes en el esquema publico."""
    next_month = _month(datetime.now(UTC).date(), 1)
    for table in PARTITIONED_TABLES:
        exists = connection.scalar(text("SELECT to_regclass(:name)"), {"name": f"public.{table}"})
        if exists is None:
            continue
        name = f"public.{table}_{next_month.year:04d}_{next_month.month:02d}"
        attached = connection.scalar(
            text(
                "SELECT EXISTS (SELECT 1 FROM pg_inherits "
                "WHERE inhparent = to_regclass(:parent) AND inhrelid = to_regclass(:child))"
            ),
            {"parent": f"public.{table}", "child": name},
        )
        if not attached:
            return True
    return False
