"""Synthetic AI acceptance scenario."""

from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import event
from sqlalchemy.orm import Session

from lockus.db.engine import get_engine
from lockus.db.models.customers import (
    ConsentRecord,
    Contact,
    Customer,
    CustomerContact,
    UnitAccessGrant,
    UnitCustomerAssignment,
)
from lockus.db.models.events import GpsEvent
from lockus.db.models.messaging import Conversation, InboundMessage
from lockus.db.models.whatsapp_access import WhatsAppSession
from lockus.db.models.wialon import Unit, WialonIntegration
from lockus.db.partitions import ensure_partitions
from tests.support.factories import make_tenant


@pytest.fixture
def world(clean_db):
    engine = get_engine()

    @event.listens_for(engine, "do_connect")
    def connect_timeout(_dialect, _record, _arguments, parameters):
        parameters["connect_timeout"] = 10

    with Session(engine, expire_on_commit=False) as db:
        tenant = make_tenant(db)
        integration = WialonIntegration(
            tenant_id=tenant.id,
            name="Synthetic",
            base_url="https://example.invalid",
            secret_ref="TEST_TOKEN",
            webhook_secret_ref="TEST_WEBHOOK",
        )
        customer = Customer(tenant_id=tenant.id, name="Synthetic customer")
        contact = Contact(tenant_id=tenant.id, full_name="Synthetic", phone_e164="+525555555555")
        db.add_all([integration, customer, contact])
        db.flush()
        unit = Unit(
            tenant_id=tenant.id,
            integration_id=integration.id,
            external_id="42",
            name="Secret truck",
        )
        conversation = Conversation(
            tenant_id=tenant.id,
            contact_id=contact.id,
            status="open",
            window_expires_at=datetime.now(UTC) + timedelta(hours=1),
        )
        db.add_all([unit, conversation])
        db.flush()
        now = datetime.now(UTC)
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
                    occurred_at=now - timedelta(days=1),
                ),
                UnitCustomerAssignment(
                    tenant_id=tenant.id,
                    unit_id=unit.id,
                    customer_id=customer.id,
                    valid_from=now - timedelta(days=1),
                ),
                UnitAccessGrant(
                    tenant_id=tenant.id,
                    unit_id=unit.id,
                    contact_id=contact.id,
                    valid_from=now - timedelta(hours=2),
                ),
            ]
        )
        ensure_partitions(db, months_ahead=0)
        db.add(
            GpsEvent(
                tenant_id=tenant.id,
                integration_id=integration.id,
                unit_id=unit.id,
                occurred_at=now - timedelta(minutes=20),
                event_type="position",
                lat=19,
                lon=-99,
                address="Secret location",
            )
        )
        inbound = InboundMessage(
            tenant_id=tenant.id,
            conversation_id=conversation.id,
            contact_id=contact.id,
            wamid="synthetic",
            msg_type="text",
            body="Where?",
            received_at=now,
        )
        db.add(inbound)
        db.commit()
        yield db, tenant, customer, contact, unit, conversation, inbound
    event.remove(engine, "do_connect", connect_timeout)
