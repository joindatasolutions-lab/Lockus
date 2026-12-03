"""Discovery no debe guardar inventario parcial si Wialon falla."""

import hashlib
import hmac
import json
from datetime import UTC, datetime, timedelta

import httpx2
import pytest
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from lockus.ai.client import FakeAIClient
from lockus.ai.gateway import answer_inbound
from lockus.ai.handoff import HANDOFF_TEXT
from lockus.db.engine import get_engine
from lockus.db.models.capture import TestNumber as AllowedNumber
from lockus.db.models.customers import ConsentRecord, Contact, Customer, CustomerContact
from lockus.db.models.events import MessageTemplate, OutboundMessage
from lockus.db.models.messaging import Conversation
from lockus.db.models.queue import InboxEvent, OutboxEvent
from lockus.db.models.whatsapp_access import WhatsAppSession
from lockus.db.models.wialon import Unit, WialonIntegration
from lockus.integrations.wialon.client import HttpWialonClient
from lockus.integrations.wialon.discovery import discovery
from lockus.messaging.fake import FakeWhatsAppProvider
from lockus.messaging.provider import TransientError
from lockus.queue.inbox import drain_batch
from lockus.queue.pubsub import get_publisher
from lockus.services.event_worker import app as event_app  # noqa: F401
from lockus.services.ingress import app as ingress_app
from lockus.services.messaging_worker import app as messaging_app  # noqa: F401
from lockus.services.platform_api import app as platform_app
from tests.support.client import login_as, make_client
from tests.support.factories import make_tenant, make_user


def test_wialon_transport_outage(clean_db: str, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("TEST_TOKEN", "synthetic")

    def fail(request: httpx2.Request) -> httpx2.Response:
        raise httpx2.ConnectError("injected", request=request)

    client = HttpWialonClient("https://test.invalid", "TEST_TOKEN", httpx2.MockTransport(fail))
    try:
        with Session(get_engine()) as db:
            tenant = make_tenant(db)
            integration = WialonIntegration(
                tenant_id=tenant.id,
                name="test",
                base_url="https://test.invalid",
                secret_ref="TEST_TOKEN",
                webhook_secret_ref="TEST_TOKEN",
            )
            db.add(integration)
            db.flush()
            with pytest.raises(httpx2.ConnectError):
                discovery(db, integration, client)
            assert db.scalar(select(func.count()).select_from(Unit)) == 0
            db.rollback()
    finally:
        client.close()


@pytest.mark.asyncio
async def test_meta_outage_dead_and_dashboard(
    clean_db: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    class Down(FakeWhatsAppProvider):
        def send_template(self, to: str, template_name: str, language: str, params: list[str]):
            raise TransientError("injected")

    monkeypatch.setattr("lockus.messaging.worker.configured_provider", lambda _: Down())
    publisher = get_publisher()
    publisher.messages.clear()
    with Session(get_engine(), expire_on_commit=False) as db:
        tenant = make_tenant(db)
        user = make_user(db, tenant, role="admin")
        contact = Contact(tenant_id=tenant.id, full_name="Synthetic", phone_e164="+525555555555")
        template = MessageTemplate(
            tenant_id=tenant.id,
            name="Synthetic",
            meta_template_name="synthetic",
            category="utility",
            status="approved",
            body_preview="Synthetic",
        )
        db.add_all([contact, template])
        db.flush()
        db.add_all(
            [
                ConsentRecord(
                    tenant_id=tenant.id,
                    contact_id=contact.id,
                    decision="opt_in",
                    source="admin_import",
                    occurred_at=datetime.now(UTC) - timedelta(minutes=1),
                ),
                AllowedNumber(tenant_id=tenant.id, phone_e164=contact.phone_e164),
            ]
        )
        for index in range(2):
            outbound = OutboundMessage(
                tenant_id=tenant.id,
                contact_id=contact.id,
                kind="template",
                category="utility",
                body_rendered="Synthetic",
                params=[],
                template_id=template.id,
                status="queued",
            )
            db.add(outbound)
            db.flush()
            db.add(
                OutboxEvent(
                    tenant_id=tenant.id,
                    kind="send_message",
                    dedupe_key=f"outage-{index}",
                    payload={"outbound_message_id": str(outbound.id)},
                )
            )
        db.commit()
        from lockus.core.config import get_settings

        for _ in range(get_settings().OUTBOX_MAX_ATTEMPTS):
            drain_batch(OutboxEvent, publisher)
            db.execute(
                update(OutboxEvent)
                .where(OutboxEvent.status == "pending")
                .values(available_at=datetime.now(UTC) - timedelta(seconds=1))
            )
            db.commit()
        assert (
            db.scalar(
                select(func.count()).select_from(OutboxEvent).where(OutboxEvent.status == "dead")
            )
            == 2
        )
        assert (
            len([m for m in publisher.messages if m.topic == get_settings().PUBSUB_TOPIC_DLQ]) == 2
        )
    async with make_client(platform_app) as client:
        await login_as(client, user)
        response = await client.get("/api/v1/dashboard/summary")
        assert response.status_code == 200
        assert response.json()["dead"] == 2


@pytest.mark.asyncio
async def test_openai_outage_from_meta_webhook(
    clean_db: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    fake = FakeAIClient([TimeoutError("injected")])
    monkeypatch.setattr(
        "lockus.messaging.inbound.answer_inbound",
        lambda db, inbound: answer_inbound(db, inbound, client=fake),
    )
    with Session(get_engine()) as db:
        tenant = make_tenant(db)
        tenant.meta_phone_number_id = "synthetic-phone"
        contact = Contact(tenant_id=tenant.id, full_name="Synthetic", phone_e164="+525555555555")
        customer = Customer(tenant_id=tenant.id, name="Synthetic")
        db.add_all([contact, customer])
        db.flush()
        db.add_all(
            [
                CustomerContact(
                    tenant_id=tenant.id, customer_id=customer.id, contact_id=contact.id
                ),
                WhatsAppSession(
                    tenant_id=tenant.id,
                    contact_id=contact.id,
                    phone_e164=contact.phone_e164,
                    started_at=datetime.now(UTC) - timedelta(minutes=1),
                    expires_at=datetime.now(UTC) + timedelta(hours=24),
                    last_message_at=datetime.now(UTC),
                ),
                ConsentRecord(
                    tenant_id=tenant.id,
                    contact_id=contact.id,
                    decision="opt_in",
                    source="admin_import",
                    occurred_at=datetime.now(UTC) - timedelta(minutes=1),
                ),
            ]
        )
        db.commit()
    body = json.dumps(
        {
            "entry": [
                {
                    "changes": [
                        {
                            "value": {
                                "metadata": {"phone_number_id": "synthetic-phone"},
                                "messages": [
                                    {
                                        "id": "synthetic-wamid",
                                        "from": "525555555555",
                                        "type": "text",
                                        "timestamp": str(int(datetime.now(UTC).timestamp())),
                                        "text": {"body": "Donde esta mi unidad"},
                                    }
                                ],
                            }
                        }
                    ]
                }
            ]
        }
    ).encode()
    signature = "sha256=" + hmac.new(b"test-app-secret", body, hashlib.sha256).hexdigest()
    async with make_client(ingress_app) as client:
        response = await client.post(
            "/webhooks/meta", content=body, headers={"X-Hub-Signature-256": signature}
        )
        assert response.status_code == 200
    assert drain_batch(InboxEvent, get_publisher()) == 1
    with Session(get_engine()) as db:
        conversation = db.scalar(select(Conversation))
        reply = db.scalar(select(OutboundMessage))
        assert conversation is not None and conversation.needs_human
        assert reply is not None and reply.body_rendered == HANDOFF_TEXT
        assert (
            HANDOFF_TEXT
            == "En este momento no puedo consultar tu unidad. Te paso con una persona del equipo."
        )
