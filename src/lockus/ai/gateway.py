"""Gateway for inbound text; no external call is made in a database transaction."""

import time
import uuid
from contextlib import suppress
from datetime import UTC, datetime
from datetime import time as day_time
from decimal import Decimal

import structlog
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from lockus.ai.client import AIClient, FakeAIClient, OpenAIResponsesClient
from lockus.ai.handoff import HANDOFF_TEXT
from lockus.ai.loop import run_loop
from lockus.ai.memory import load_history
from lockus.core.config import get_settings
from lockus.db.models.ai import AIRun
from lockus.db.models.customers import ConsentRecord, Contact, CustomerContact
from lockus.db.models.events import OutboundMessage
from lockus.db.models.finops import Budget, UsageEvent
from lockus.db.models.messaging import Conversation, InboundMessage
from lockus.db.models.queue import OutboxEvent
from lockus.db.models.whatsapp_access import WhatsAppSession
from lockus.db.session import session_scope
from lockus.finops.rates import find_rate
from lockus.finops.usage import record_ai_usage
from lockus.queue.pubsub import get_publisher

logger = structlog.get_logger(__name__)


def _budget_allows(
    tenant_id: uuid.UUID, customer_id: uuid.UUID, counts: tuple[int, int, int]
) -> bool:
    now = datetime.now(UTC)
    with session_scope() as session:
        limit = session.scalar(
            select(Budget.limit_value)
            .where(
                Budget.tenant_id == tenant_id,
                Budget.customer_id == customer_id,
                Budget.scope_type == "customer",
                Budget.metric == "ai_cost_usd",
                Budget.period == "day",
                Budget.is_active.is_(True),
            )
            .limit(1)
        )
        spent = session.scalar(
            select(func.coalesce(func.sum(UsageEvent.cost_estimated_usd), 0)).where(
                UsageEvent.tenant_id == tenant_id,
                UsageEvent.customer_id == customer_id,
                UsageEvent.kind == "openai_call",
                UsageEvent.occurred_at >= datetime.combine(now.date(), day_time.min, tzinfo=UTC),
                UsageEvent.occurred_at <= now,
            )
        )
        runs_today = session.scalar(
            select(func.count()).where(
                UsageEvent.tenant_id == tenant_id,
                UsageEvent.customer_id == customer_id,
                UsageEvent.kind == "openai_call",
                UsageEvent.occurred_at >= datetime.combine(now.date(), day_time.min, tzinfo=UTC),
                UsageEvent.occurred_at <= now,
            )
        )
        if int(runs_today or 0) >= get_settings().AI_DAILY_RUNS_CAP_DEFAULT:
            return False
        pending_cost = Decimal(0)
        for count, component in zip(counts, ("input", "cached_input", "output"), strict=True):
            rate = find_rate(
                session, "openai", get_settings().OPENAI_MODEL, "*", component, now.date()
            )
            if rate is not None and rate.status == "official" and rate.price_usd is not None:
                pending_cost += Decimal(count) * rate.price_usd / Decimal(1000000)
        return Decimal(spent or 0) + pending_cost < (
            limit if limit is not None else get_settings().AI_DAILY_USD_CAP_DEFAULT
        )


def answer_inbound(
    session: Session, inbound_message: InboundMessage, *, client: AIClient | None = None
) -> str:
    settings = get_settings()
    tenant_id, contact_id, conversation_id = (
        inbound_message.tenant_id,
        inbound_message.contact_id,
        inbound_message.conversation_id,
    )
    contact = session.scalar(
        select(Contact).where(Contact.tenant_id == tenant_id, Contact.id == contact_id)
    )
    conversation = session.scalar(
        select(Conversation).where(
            Conversation.tenant_id == tenant_id,
            Conversation.id == conversation_id,
            Conversation.contact_id == contact_id,
        )
    )
    now = datetime.now(UTC)
    access = session.scalar(
        select(WhatsAppSession).where(
            WhatsAppSession.tenant_id == tenant_id,
            WhatsAppSession.contact_id == contact_id,
            WhatsAppSession.revoked_at.is_(None),
            WhatsAppSession.expires_at > now,
        )
    )
    if access is None:
        return ""
    access_id, destination = access.id, access.phone_e164
    if (
        conversation is None
        or conversation.status != "open"
        or conversation.window_expires_at is None
        or conversation.window_expires_at <= now
    ):
        return ""
    consent = session.scalar(
        select(ConsentRecord.decision)
        .where(
            ConsentRecord.tenant_id == tenant_id,
            ConsentRecord.contact_id == contact_id,
            ConsentRecord.occurred_at <= now,
        )
        .order_by(ConsentRecord.occurred_at.desc(), ConsentRecord.id.desc())
        .limit(1)
    )
    customers = session.scalars(
        select(CustomerContact.customer_id).where(
            CustomerContact.tenant_id == tenant_id, CustomerContact.contact_id == contact_id
        )
    ).all()
    if contact is None or contact.status != "active" or consent != "opt_in":
        return ""
    customer_id = customers[0] if len(customers) == 1 else None
    run = AIRun(
        id=uuid.uuid7(),
        tenant_id=tenant_id,
        conversation_id=conversation_id,
        customer_id=customer_id,
        model=settings.OPENAI_MODEL,
        status="error",
        tokens_in=0,
        tokens_cached=0,
        tokens_out=0,
        latency_ms=0,
    )
    run_id = run.id
    inbound_id = inbound_message.id
    since = max(access.started_at, conversation.memory_since or access.started_at)
    body = inbound_message.body or ""
    session.add(run)
    inbound_message.ai_run_id = run.id
    session.commit()
    start = time.monotonic()
    tokens_in = tokens_cached = tokens_out = 0
    try:
        if customer_id is None:
            answer, status = HANDOFF_TEXT, "handoff"
        else:
            history: list[dict[str, str]] = []
            try:
                with session_scope() as memory_db:
                    history = load_history(
                        memory_db,
                        tenant_id,
                        conversation_id,
                        contact_id,
                        since,
                        settings.AI_MAX_HISTORY_MESSAGES,
                        settings.AI_MAX_HISTORY_CHARS,
                        exclude_inbound_id=inbound_id,
                        exclude_outbound_where=OutboundMessage.authentication.is_(True),
                    )
            except Exception as error:
                history = []
                # Exception text/SQL parameters may contain private message bodies.
                logger.error(
                    "ai_history_load_failed",
                    tenant_id=str(tenant_id),
                    conversation_id=str(conversation_id),
                    error_type=type(error).__name__,
                )
            adapter = client or (
                OpenAIResponsesClient() if settings.AI_PROVIDER == "openai" else FakeAIClient()
            )
            answer, status, tokens_in, tokens_cached, tokens_out = run_loop(
                adapter,
                body,
                tenant_id,
                contact_id,
                run_id,
                settings.AI_MAX_TOOL_ITERATIONS,
                lambda a, b, c: _budget_allows(tenant_id, customer_id, (a, b, c)),
                history=history,
            )
    except Exception:
        answer, status = HANDOFF_TEXT, "error"
    reply_queued = False
    with session_scope() as db:
        saved = db.get(AIRun, run_id)
        conversation = db.scalar(
            select(Conversation).where(
                Conversation.tenant_id == tenant_id, Conversation.id == conversation_id
            )
        )
        if saved is None or conversation is None:
            raise ValueError("missing_ai_run")
        saved.status = status
        saved.latency_ms = int((time.monotonic() - start) * 1000)
        saved.tokens_in, saved.tokens_cached, saved.tokens_out = (
            tokens_in,
            tokens_cached,
            tokens_out,
        )
        if status != "ok":
            conversation.needs_human = True
        if status != "blocked_by_budget" or tokens_in or tokens_cached or tokens_out:
            record_ai_usage(
                db,
                tenant_id=tenant_id,
                customer_id=customer_id,
                source_id=run_id,
                occurred_at=now,
                model=settings.OPENAI_MODEL,
                tokens_in=tokens_in,
                tokens_cached=tokens_cached,
                tokens_out=tokens_out,
            )
        consent = db.scalar(
            select(ConsentRecord.decision)
            .where(
                ConsentRecord.tenant_id == tenant_id,
                ConsentRecord.contact_id == contact_id,
                ConsentRecord.occurred_at <= datetime.now(UTC),
            )
            .order_by(ConsentRecord.occurred_at.desc(), ConsentRecord.id.desc())
            .limit(1)
        )
        contact = db.scalar(
            select(Contact).where(Contact.tenant_id == tenant_id, Contact.id == contact_id)
        )
        access = db.scalar(
            select(WhatsAppSession)
            .where(
                WhatsAppSession.tenant_id == tenant_id,
                WhatsAppSession.id == access_id,
                WhatsAppSession.contact_id == contact_id,
                WhatsAppSession.phone_e164 == destination,
                WhatsAppSession.revoked_at.is_(None),
                WhatsAppSession.expires_at > datetime.now(UTC),
            )
            .with_for_update()
        )
        if (
            consent == "opt_in"
            and access is not None
            and contact is not None
            and contact.status == "active"
            and conversation.status == "open"
            and conversation.window_expires_at is not None
            and conversation.window_expires_at > datetime.now(UTC)
        ):
            message_id = uuid.uuid7()
            db.add(
                OutboundMessage(
                    id=message_id,
                    tenant_id=tenant_id,
                    customer_id=customer_id,
                    contact_id=contact_id,
                    destination_phone_e164=destination,
                    conversation_id=conversation_id,
                    kind="text",
                    category="service",
                    body_rendered=answer,
                    params=[],
                    status="queued",
                )
            )
            db.add(
                OutboxEvent(
                    tenant_id=tenant_id,
                    dedupe_key=f"ai:{run_id}",
                    payload={"outbound_message_id": str(message_id)},
                    kind="send_message",
                )
            )
            reply_queued = True
    if reply_queued:
        # Pub/Sub solo despierta al messaging-worker; el aviso va despues de confirmar.
        with suppress(Exception):
            get_publisher().publish(get_settings().PUBSUB_TOPIC_OUTBOUND, str(run_id).encode(), {})
    return answer
