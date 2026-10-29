from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from lockus.db.engine import get_engine
from lockus.db.models.capture import TestNumber as AllowedNumber
from lockus.db.models.customers import ConsentRecord, Contact
from lockus.db.models.events import MessageTemplate, OutboundMessage
from lockus.db.models.queue import OutboxEvent
from lockus.messaging.fake import FakeWhatsAppProvider
from lockus.messaging.provider import TransientError
from lockus.queue.inbox import drain_batch
from lockus.queue.pubsub import get_publisher
from lockus.services.messaging_worker import app  # noqa: F401
from tests.support.factories import make_tenant


@pytest.mark.db
@pytest.mark.parametrize(
    ("allow", "consent", "expected"),
    [(True, "opt_in", "sent"), (False, "opt_in", "failed"), (True, "opt_out", "failed")],
)
def test_send_enforces_consent_and_test_allowlist(
    clean_db: str, monkeypatch: pytest.MonkeyPatch, allow: bool, consent: str, expected: str
) -> None:
    fake = FakeWhatsAppProvider()
    monkeypatch.setattr("lockus.messaging.worker.configured_provider", lambda phone_id: fake)
    with Session(get_engine(), expire_on_commit=False) as db:
        tenant = make_tenant(db)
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
        db.add(
            ConsentRecord(
                tenant_id=tenant.id,
                contact_id=contact.id,
                decision=consent,
                source="admin_import",
                occurred_at=datetime.now(UTC) - timedelta(minutes=1),
            )
        )
        if allow:
            db.add(AllowedNumber(tenant_id=tenant.id, phone_e164=contact.phone_e164))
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
                dedupe_key="synthetic",
                payload={"outbound_message_id": str(outbound.id)},
            )
        )
        db.commit()
        drain_batch(OutboxEvent, get_publisher())
        db.expire_all()
        result = db.scalar(select(OutboundMessage).where(OutboundMessage.id == outbound.id))
        assert result is not None and result.status == expected
        assert len(fake.sent) == (1 if expected == "sent" else 0)
        if expected == "sent":
            assert result.wamid is not None and result.wamid.startswith("wamid.FAKE.")
        elif consent == "opt_out":
            assert result.failure_code == "consent_revoked"
        else:
            assert result.failure_code == "test_number_not_allowed"


@pytest.mark.db
def test_text_without_open_window_is_not_sent(
    clean_db: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    fake = FakeWhatsAppProvider()
    monkeypatch.setattr("lockus.messaging.worker.configured_provider", lambda phone_id: fake)
    with Session(get_engine(), expire_on_commit=False) as db:
        tenant = make_tenant(db)
        contact = Contact(tenant_id=tenant.id, full_name="Synthetic", phone_e164="+525555555555")
        db.add(contact)
        db.flush()
        db.add(
            ConsentRecord(
                tenant_id=tenant.id,
                contact_id=contact.id,
                decision="opt_in",
                source="admin_import",
                occurred_at=datetime.now(UTC) - timedelta(minutes=1),
            )
        )
        outbound = OutboundMessage(
            tenant_id=tenant.id,
            contact_id=contact.id,
            kind="text",
            category="service",
            body_rendered="Synthetic",
            params=[],
            status="queued",
        )
        db.add(outbound)
        db.flush()
        db.add(
            OutboxEvent(
                tenant_id=tenant.id,
                kind="send_message",
                dedupe_key="window",
                payload={"outbound_message_id": str(outbound.id)},
            )
        )
        db.commit()
        drain_batch(OutboxEvent, get_publisher())
        db.expire_all()
        result = db.scalar(select(OutboundMessage).where(OutboundMessage.id == outbound.id))
        assert result is not None and (result.status, result.failure_code) == (
            "failed",
            "window_closed",
        )
        assert not fake.sent


@pytest.mark.db
@pytest.mark.parametrize("failures", [2, 6])
def test_transient_retry_and_dlq(
    clean_db: str, monkeypatch: pytest.MonkeyPatch, failures: int
) -> None:
    class Flaky(FakeWhatsAppProvider):
        count = 0

        def send_template(self, to: str, template_name: str, language: str, params: list[str]):
            self.count += 1
            if self.count <= failures:
                raise TransientError("provider_unavailable")
            return super().send_template(to, template_name, language, params)

    fake = Flaky()
    monkeypatch.setattr("lockus.messaging.worker.configured_provider", lambda phone_id: fake)
    publisher = get_publisher()
    publisher.messages.clear()
    with Session(get_engine(), expire_on_commit=False) as db:
        tenant = make_tenant(db)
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
                dedupe_key="retry",
                payload={"outbound_message_id": str(outbound.id)},
            )
        )
        db.commit()
        for _ in range(min(failures + 1, 6)):
            drain_batch(OutboxEvent, publisher)
            db.execute(
                update(OutboxEvent)
                .where(OutboxEvent.dedupe_key == "retry")
                .values(available_at=datetime.now(UTC) - timedelta(seconds=1))
            )
            db.commit()
        db.expire_all()
        result = db.scalar(select(OutboundMessage).where(OutboundMessage.id == outbound.id))
        outbox = db.scalar(select(OutboxEvent).where(OutboxEvent.dedupe_key == "retry"))
        assert result is not None and outbox is not None
        if failures == 2:
            assert (result.status, result.attempts, outbox.status) == ("sent", 3, "done")
        else:
            assert (result.status, result.attempts, outbox.status) == ("failed", 6, "dead")
            assert any(message.topic == "lockus-dlq" for message in publisher.messages)
