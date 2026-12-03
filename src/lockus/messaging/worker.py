"""Send claimed outbox messages after rechecking delivery policy."""

import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy import func, select

from lockus.core.config import get_settings
from lockus.db.models.capture import TestNumber
from lockus.db.models.core import Tenant
from lockus.db.models.customers import ConsentRecord, Contact
from lockus.db.models.events import MessageTemplate, OutboundMessage
from lockus.db.models.messaging import Conversation
from lockus.db.models.queue import OutboxEvent
from lockus.db.models.whatsapp_access import WhatsAppAccessState, WhatsAppSession
from lockus.db.session import session_scope
from lockus.domain.clients.consents import chat_decision
from lockus.finops.budgets import budget_allows
from lockus.finops.killswitch import kill_switch_active as setting_enabled
from lockus.finops.usage import record_message_usage
from lockus.messaging.fake import FakeWhatsAppProvider
from lockus.messaging.meta import MetaCloudProvider
from lockus.messaging.provider import PermanentError, TransientError, WhatsAppProvider
from lockus.queue.claim import QueueEvent, owned_update
from lockus.queue.inbox import drain_batch
from lockus.queue.pubsub import Publisher


def kill_switch_active() -> bool:
    """Check the global pause before claiming outbox rows."""
    with session_scope() as session:
        return setting_enabled(session)


def drain_outbox(publisher: Publisher) -> dict[str, bool | int]:
    """Pause before claiming any outbox rows when the global switch is on."""
    if kill_switch_active():
        return {"paused": True}
    return {"paused": False, "processed": drain_batch(OutboxEvent, publisher)}


def configured_provider(phone_id: str | None) -> WhatsAppProvider:
    settings = get_settings()
    if settings.WHATSAPP_PROVIDER == "fake":
        return FakeWhatsAppProvider()
    if not phone_id:
        raise PermanentError("provider_not_configured")
    return MetaCloudProvider(settings.META_GRAPH_VERSION, phone_id, settings.META_ACCESS_TOKEN)


def process_send(row: QueueEvent) -> None:
    if not isinstance(row, OutboxEvent):
        raise ValueError("invalid_outbox")
    message_id = uuid.UUID(str(row.payload.get("outbound_message_id")))
    now = datetime.now(UTC)
    with session_scope() as session:
        owned = session.scalar(
            select(OutboxEvent.id)
            .where(
                OutboxEvent.id == row.id,
                OutboxEvent.tenant_id == row.tenant_id,
                OutboxEvent.status == "processing",
                OutboxEvent.attempts == row.attempts,
                OutboxEvent.locked_until == row.locked_until,
                OutboxEvent.locked_until >= func.now(),
            )
            .with_for_update()
        )
        if owned is None:
            return
        if setting_enabled(session):
            session.execute(
                owned_update(row).values(
                    status="pending", locked_until=None, attempts=row.attempts - 1
                )
            )
            return
        message = session.scalar(
            select(OutboundMessage)
            .where(OutboundMessage.tenant_id == row.tenant_id, OutboundMessage.id == message_id)
            .with_for_update()
        )
        if message is not None and message.status == "sending":
            if row.attempts >= get_settings().OUTBOX_MAX_ATTEMPTS:
                message.status = "failed"
                message.failure_code = "send_in_progress"
                session.flush()
                session.commit()
            raise TransientError("send_in_progress")
        if message is None or message.status != "queued":
            return
        contact = session.scalar(
            select(Contact).where(
                Contact.tenant_id == row.tenant_id, Contact.id == message.contact_id
            )
        )
        tenant = session.get(Tenant, row.tenant_id)
        phone = message.destination_phone_e164 or (contact.phone_e164 if contact else None)
        consent = None
        if contact is not None and phone is not None and not message.authentication:
            if message.conversation_id is not None and message.rule_id is None:
                consent = chat_decision(session, row.tenant_id, contact.id, phone, now)
            else:
                consent = session.scalar(
                    select(ConsentRecord.decision)
                    .where(
                        ConsentRecord.tenant_id == row.tenant_id,
                        ConsentRecord.contact_id == contact.id,
                        ConsentRecord.occurred_at <= now,
                        ConsentRecord.source != "wialon_login",
                    )
                    .order_by(ConsentRecord.occurred_at.desc(), ConsentRecord.id.desc())
                    .limit(1)
                )
        requires_session = not message.authentication and bool(message.destination_phone_e164)
        access_method = None
        if requires_session:
            access_method = session.scalar(
                select(WhatsAppSession.method).where(
                    WhatsAppSession.tenant_id == row.tenant_id,
                    WhatsAppSession.contact_id == message.contact_id,
                    WhatsAppSession.phone_e164 == phone,
                    WhatsAppSession.revoked_at.is_(None),
                    WhatsAppSession.started_at <= now,
                    WhatsAppSession.expires_at > now,
                )
            )
        wialon_chat = (
            access_method == "wialon"
            and contact is not None
            and phone == contact.phone_e164
            and message.conversation_id is not None
            and message.rule_id is None
        )
        code = None
        if tenant is None or phone is None:
            code = "consent_revoked"
        elif message.authentication:
            # This is the sole consent exception: a fixed reply to this sender's own message.
            recent_sender = session.scalar(
                select(WhatsAppAccessState.id).where(
                    WhatsAppAccessState.tenant_id == row.tenant_id,
                    WhatsAppAccessState.phone_e164 == phone,
                    WhatsAppAccessState.last_message_at > now - timedelta(hours=24),
                    WhatsAppAccessState.last_message_at <= now,
                )
            )
            if (
                message.kind != "text"
                or message.category != "service"
                or message.destination_phone_e164 is None
                or recent_sender is None
            ):
                code = "window_closed"
        elif (
            contact is None
            or (contact.status != "active" and not wialon_chat)
            or consent != "opt_in"
        ):
            code = "consent_revoked"
        template = None
        if not code and message.kind == "text" and not message.authentication:
            conversation = session.scalar(
                select(Conversation).where(
                    Conversation.tenant_id == row.tenant_id,
                    Conversation.id == message.conversation_id,
                    Conversation.contact_id == message.contact_id,
                )
            )
            if (
                conversation is None
                or conversation.window_expires_at is None
                or conversation.window_expires_at <= now
            ):
                code = "window_closed"
        elif not code and message.kind == "template":
            template = session.scalar(
                select(MessageTemplate).where(
                    MessageTemplate.tenant_id == row.tenant_id,
                    MessageTemplate.id == message.template_id,
                )
            )
            if template is None or template.status != "approved":
                code = "template_not_approved"
        if not code and requires_session and access_method is None:
            code = "session_required"
        if not code and not budget_allows(session, row.tenant_id, message.customer_id, now):
            code = "blocked_by_budget"
        if (
            not code
            and tenant is not None
            and (tenant.test_mode or message.test_run_id is not None)
        ):
            allowed = session.scalar(
                select(TestNumber.id).where(
                    TestNumber.tenant_id == row.tenant_id,
                    TestNumber.phone_e164 == phone,
                    TestNumber.is_active.is_(True),
                )
            )
            if allowed is None:
                code = "test_number_not_allowed"
        if code:
            message.status = "blocked_by_budget" if code == "blocked_by_budget" else "failed"
            message.failure_code = code
            return
        assert phone is not None and tenant is not None
        message.status = "sending"
        message.sending_started_at = now
        message.attempts += 1
        phone_id = tenant.meta_phone_number_id
        kind, body, params = message.kind, message.body_rendered, list(message.params)
        template_name = template.meta_template_name if template else ""
        language = template.language if template else ""
    # A switch enabled while policies were evaluated must return the lease without a retry.
    with session_scope() as session:
        if setting_enabled(session):
            message = session.scalar(
                select(OutboundMessage)
                .where(OutboundMessage.tenant_id == row.tenant_id, OutboundMessage.id == message_id)
                .with_for_update()
            )
            released = session.scalar(
                owned_update(row)
                .values(status="pending", locked_until=None, attempts=row.attempts - 1)
                .returning(OutboxEvent.id)
            )
            if released is not None and message is not None and message.status == "sending":
                message.status = "queued"
                message.sending_started_at = None
                message.attempts -= 1
            return
    try:
        provider = configured_provider(phone_id)
        result = (
            provider.send_template(phone, template_name, language, params)
            if kind == "template"
            else provider.send_text(phone, body)
        )
    except (TransientError, PermanentError) as exc:
        with session_scope() as session:
            message = session.scalar(
                select(OutboundMessage)
                .where(OutboundMessage.tenant_id == row.tenant_id, OutboundMessage.id == message_id)
                .with_for_update()
            )
            if message is not None and message.status == "sending":
                retry = (
                    isinstance(exc, TransientError)
                    and row.attempts < get_settings().OUTBOX_MAX_ATTEMPTS
                )
                message.status = "queued" if retry else "failed"
                message.failure_code = exc.code
        if isinstance(exc, TransientError):
            raise
        return
    finally:
        if "provider" in locals() and isinstance(provider, MetaCloudProvider):
            provider.close()
    with session_scope() as session:
        message = session.scalar(
            select(OutboundMessage)
            .where(OutboundMessage.tenant_id == row.tenant_id, OutboundMessage.id == message_id)
            .with_for_update()
        )
        if message is not None and message.status == "sending":
            message.status = "sent"
            message.wamid = result.wamid
            message.provider = "fake" if isinstance(provider, FakeWhatsAppProvider) else "meta"
            message.sent_at = datetime.now(UTC)
            record_message_usage(session, message, phone, message.sent_at)
