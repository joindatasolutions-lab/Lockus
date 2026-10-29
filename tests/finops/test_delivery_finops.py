from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from lockus.db.engine import get_engine
from lockus.db.models.core import AuditLog, SystemSetting
from lockus.db.models.customers import ConsentRecord, Contact, Customer
from lockus.db.models.events import MessageTemplate, OutboundMessage
from lockus.db.models.finops import Budget, RateCard, UsageEvent
from lockus.db.models.queue import OutboxEvent
from lockus.finops.seed import seed_rate_cards
from lockus.finops.usage import record_message_usage
from lockus.messaging.fake import FakeWhatsAppProvider
from lockus.queue.inbox import drain_batch
from lockus.queue.pubsub import get_publisher
from lockus.services.messaging_worker import app  # noqa: F401
from tests.support.factories import make_tenant


def setup_message(session: Session) -> tuple[OutboundMessage, OutboxEvent]:
    tenant = make_tenant(session, test_mode=False)
    customer = Customer(tenant_id=tenant.id, name="Synthetic")
    contact = Contact(tenant_id=tenant.id, full_name="Synthetic", phone_e164="+525555555555")
    template = MessageTemplate(
        tenant_id=tenant.id,
        name="Synthetic",
        meta_template_name="synthetic",
        category="utility",
        status="approved",
        body_preview="Synthetic",
    )
    session.add_all([customer, contact, template])
    session.flush()
    session.add(
        ConsentRecord(
            tenant_id=tenant.id,
            contact_id=contact.id,
            decision="opt_in",
            source="admin_import",
            occurred_at=datetime.now(UTC) - timedelta(minutes=1),
        )
    )
    msg = OutboundMessage(
        tenant_id=tenant.id,
        customer_id=customer.id,
        contact_id=contact.id,
        kind="template",
        category="utility",
        body_rendered="Synthetic",
        params=[],
        template_id=template.id,
        status="queued",
    )
    session.add(msg)
    session.flush()
    row = OutboxEvent(
        tenant_id=tenant.id,
        kind="send_message",
        dedupe_key="send",
        payload={"outbound_message_id": str(msg.id)},
    )
    session.add(row)
    session.commit()
    return msg, row


@pytest.mark.db
@pytest.mark.parametrize("action", ["block", "alert"])
def test_budget_and_message_metering(
    clean_db: str, monkeypatch: pytest.MonkeyPatch, action: str
) -> None:
    fake = FakeWhatsAppProvider()
    monkeypatch.setattr("lockus.messaging.worker.configured_provider", lambda _: fake)
    with Session(get_engine(), expire_on_commit=False) as session:
        msg, row = setup_message(session)
        seed_rate_cards(session)
        session.add(
            UsageEvent(
                tenant_id=msg.tenant_id,
                customer_id=msg.customer_id,
                occurred_at=datetime.now(UTC) - timedelta(seconds=1),
                kind="whatsapp_message",
                feature="alert",
                quantity=Decimal(1),
                cost_status="pending_official_rate",
                source_type="outbound_message",
                source_id=__import__("uuid").uuid7(),
            )
        )
        budget = Budget(
            tenant_id=msg.tenant_id,
            customer_id=msg.customer_id,
            scope_type="customer",
            metric="messages",
            period="day",
            limit_value=Decimal(1),
            action=action,
        )
        session.add(budget)
        session.commit()
        drain_batch(OutboxEvent, get_publisher())
        session.expire_all()
        assert session.get(OutboundMessage, (msg.id, msg.created_at)).status == (
            "blocked_by_budget" if action == "block" else "sent"
        )
        assert len(fake.sent) == (0 if action == "block" else 1)
        assert (
            session.scalar(
                select(AuditLog).where(
                    AuditLog.action == ("budget.blocked" if action == "block" else "budget.alert")
                )
            )
            is not None
        )
        assert session.get(Budget, budget.id).notified_period == datetime.now(UTC).date()
        event = session.scalar(select(UsageEvent).where(UsageEvent.source_id == msg.id))
        if action == "alert":
            assert (
                event is not None
                and event.cost_estimated_usd is None
                and event.cost_status == "pending_official_rate"
            )
            record_message_usage(session, msg, "+525555555555", datetime.now(UTC))
            session.commit()
            assert (
                len(session.scalars(select(UsageEvent).where(UsageEvent.source_id == msg.id)).all())
                == 1
            )
        else:
            assert event is None


@pytest.mark.db
def test_pause_after_claim_returns_lease(clean_db: str, monkeypatch: pytest.MonkeyPatch) -> None:
    fake = FakeWhatsAppProvider()
    monkeypatch.setattr("lockus.messaging.worker.configured_provider", lambda _: fake)
    with Session(get_engine(), expire_on_commit=False) as session:
        msg, row = setup_message(session)
        session.add(SystemSetting(key="kill_switch", value=True))
        session.commit()
        drain_batch(OutboxEvent, get_publisher())
        session.expire_all()
        saved = session.get(OutboxEvent, row.id)
        assert saved is not None and saved.status == "pending" and saved.attempts == 0
        assert session.get(OutboundMessage, (msg.id, msg.created_at)).status == "queued"
        assert not fake.sent
        switch = session.get(SystemSetting, "kill_switch")
        assert switch is not None
        switch.value = False
        session.commit()
        drain_batch(OutboxEvent, get_publisher())
        session.expire_all()
        assert session.get(OutboundMessage, (msg.id, msg.created_at)).status == "sent"
        assert len(fake.sent) == 1


@pytest.mark.db
def test_pause_between_policy_and_provider(clean_db: str, monkeypatch: pytest.MonkeyPatch) -> None:
    fake = FakeWhatsAppProvider()
    monkeypatch.setattr("lockus.messaging.worker.configured_provider", lambda _: fake)
    calls = iter([False, True])
    monkeypatch.setattr("lockus.messaging.worker.setting_enabled", lambda _: next(calls))
    with Session(get_engine(), expire_on_commit=False) as session:
        msg, row = setup_message(session)
        drain_batch(OutboxEvent, get_publisher())
        session.expire_all()
        saved = session.get(OutboxEvent, row.id)
        assert saved is not None and saved.status == "pending" and saved.attempts == 0
        message = session.get(OutboundMessage, (msg.id, msg.created_at))
        assert message is not None and message.status == "queued" and message.attempts == 0
        assert not fake.sent


@pytest.mark.db
def test_message_uses_official_version(clean_db: str, monkeypatch: pytest.MonkeyPatch) -> None:
    fake = FakeWhatsAppProvider()
    monkeypatch.setattr("lockus.messaging.worker.configured_provider", lambda _: fake)
    with Session(get_engine(), expire_on_commit=False) as session:
        msg, _ = setup_message(session)
        day = datetime.now(UTC).date()
        rate = RateCard(
            provider="meta_whatsapp",
            key="utility",
            country="MX",
            unit="message",
            component="default",
            price_usd=Decimal("0.123456"),
            status="official",
            effective_from=day,
            verified_at=day,
            source_url="https://example.invalid/rate",
        )
        session.add(rate)
        session.commit()
        drain_batch(OutboxEvent, get_publisher())
        event = session.scalar(select(UsageEvent).where(UsageEvent.source_id == msg.id))
        assert event is not None and event.cost_estimated_usd == Decimal("0.123456")
        assert event.cost_status == "estimated" and event.rate_card_ids == [rate.id]
