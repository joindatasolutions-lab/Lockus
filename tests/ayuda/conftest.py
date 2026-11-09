"""Synthetic help scenario: no units or unit grants are needed."""

import shutil
import tempfile
import uuid
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from sqlalchemy.orm import Session

from lockus.db.engine import get_engine
from lockus.db.models.customers import ConsentRecord, Contact, Customer, CustomerContact
from lockus.db.models.messaging import Conversation, InboundMessage
from lockus.db.models.whatsapp_access import WhatsAppSession
from lockus.db.partitions import ensure_partitions
from tests.support.factories import make_tenant


@pytest.fixture
def article_directory() -> Iterator[Path]:
    # Inherit directory permissions under Windows restricted tokens (like tests/db).
    directory = Path(tempfile.gettempdir()) / f"lockus-ayuda-{uuid.uuid7()}"
    directory.mkdir()
    try:
        yield directory
    finally:
        assert directory.resolve().is_relative_to(Path(tempfile.gettempdir()).resolve())
        shutil.rmtree(directory)


@pytest.fixture
def help_world(clean_db):
    with Session(get_engine(), expire_on_commit=False) as db:
        tenant = make_tenant(db)
        customer = Customer(tenant_id=tenant.id, name="Cliente sintético")
        contact = Contact(tenant_id=tenant.id, full_name="Sintético", phone_e164="+525555555551")
        db.add_all([customer, contact])
        db.flush()
        now = datetime.now(UTC)
        conversation = Conversation(
            tenant_id=tenant.id,
            contact_id=contact.id,
            status="open",
            window_expires_at=now + timedelta(hours=1),
        )
        db.add(conversation)
        db.flush()
        db.add_all(
            [
                WhatsAppSession(
                    tenant_id=tenant.id,
                    contact_id=contact.id,
                    phone_e164=contact.phone_e164,
                    started_at=now - timedelta(minutes=1),
                    expires_at=now + timedelta(hours=24),
                    last_message_at=now,
                ),
                CustomerContact(
                    tenant_id=tenant.id, customer_id=customer.id, contact_id=contact.id
                ),
                ConsentRecord(
                    tenant_id=tenant.id,
                    contact_id=contact.id,
                    decision="opt_in",
                    source="admin_import",
                    occurred_at=now - timedelta(minutes=1),
                ),
            ]
        )
        inbound = InboundMessage(
            tenant_id=tenant.id,
            contact_id=contact.id,
            conversation_id=conversation.id,
            wamid="synthetic-help",
            msg_type="text",
            body="Consulta sintética",
            received_at=now,
        )
        ensure_partitions(db, months_ahead=0)
        db.add(inbound)
        db.commit()
        yield db, tenant, contact, conversation, inbound
