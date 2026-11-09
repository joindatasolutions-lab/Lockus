"""Destino opcional sobre la tabla particionada, restricciones e idempotencia Alembic."""

from datetime import UTC, datetime

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from lockus.db.models.core import Tenant
from lockus.db.models.events import OutboundMessage
from lockus.db.partitions import ensure_partitions
from tests.support.factories import make_tenant

pytestmark = pytest.mark.db


def test_partitioned_outbound_nullable_contact_destination_checks_and_default(clean_db):
    engine = create_engine(clean_db)
    try:
        with Session(engine) as db:
            tenant = make_tenant(db)
            ensure_partitions(db)
            assert (
                db.scalar(
                    text(
                        "SELECT count(*) FROM pg_attribute a "
                        "JOIN pg_inherits i ON i.inhrelid = a.attrelid "
                        "WHERE i.inhparent = 'mensajes_salientes'::regclass "
                        "AND a.attname = 'id_contacto' AND a.attnotnull"
                    )
                )
                == 0
            )
            # Tambien las particiones existentes deben dejar de exigir contacto.
            for contact, destination in [(None, None), (None, "invalid"), (None, "+012345678")]:
                with pytest.raises(IntegrityError), db.begin_nested():
                    db.add(message(tenant, contact, destination))
                    db.flush()
            row = message(tenant, None, "+5215500004321")
            db.add(row)
            db.flush()
            assert row.authentication is False
            assert row.contact_id is None
            row.authentication = True
            db.flush()
            assert (
                db.scalar(
                    text("SELECT autenticacion FROM mensajes_salientes WHERE id = :id"),
                    {"id": row.id},
                )
                is True
            )
    finally:
        engine.dispose()


def message(tenant: Tenant, contact, destination) -> OutboundMessage:
    return OutboundMessage(
        tenant_id=tenant.id,
        contact_id=contact,
        destination_phone_e164=destination,
        created_at=datetime.now(UTC),
        kind="text",
        category="service",
        body_rendered="Synthetic fixed text",
    )
