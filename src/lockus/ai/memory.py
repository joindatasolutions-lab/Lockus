"""Recent conversation texts, bounded without retaining a separate memory store."""

from datetime import datetime
from uuid import UUID

from sqlalchemy import literal, select, union_all
from sqlalchemy.orm import Session
from sqlalchemy.sql.elements import ColumnElement

from lockus.ai.handoff import HANDOFF_TEXT
from lockus.db.models.events import OutboundMessage
from lockus.db.models.messaging import Conversation, InboundMessage


def load_history(
    session: Session,
    tenant_id: UUID,
    conversation_id: UUID,
    contact_id: UUID,
    desde: datetime,
    max_messages: int,
    max_chars: int,
    *,
    exclude_inbound_id: UUID | None = None,
    exclude_outbound_where: ColumnElement[bool] | None = None,
) -> list[dict[str, str]]:
    """Return a chronological suffix of plain texts after the session boundary.

    The caller supplies max(WhatsApp session start, conversation memory boundary)
    as ``desde``. ``exclude_outbound_where`` identifies access replies using trusted
    SQL metadata, never user-provided text. The gateway supplies the dedicated
    ``mensajes_salientes.autenticacion`` marker; the authentication category
    remains excluded as an additional safeguard.
    Equal timestamps put user messages before assistant messages, then order by UUID.
    If the newest message exceeds the character budget, the suffix is empty.
    """
    if max_messages <= 0 or max_chars <= 0:
        return []

    owns_conversation = (
        select(Conversation.id)
        .where(
            Conversation.tenant_id == tenant_id,
            Conversation.id == conversation_id,
            Conversation.contact_id == contact_id,
        )
        .exists()
    )
    inbound = select(
        InboundMessage.received_at.label("occurred_at"),
        literal(0).label("direction"),
        InboundMessage.id.label("message_id"),
        literal("user").label("role"),
        InboundMessage.body.label("content"),
    ).where(
        owns_conversation,
        InboundMessage.tenant_id == tenant_id,
        InboundMessage.conversation_id == conversation_id,
        InboundMessage.contact_id == contact_id,
        InboundMessage.received_at > desde,
        InboundMessage.msg_type == "text",
        InboundMessage.body.is_not(None),
        InboundMessage.body != HANDOFF_TEXT,
    )
    if exclude_inbound_id is not None:
        inbound = inbound.where(InboundMessage.id != exclude_inbound_id)

    outbound = select(
        OutboundMessage.created_at.label("occurred_at"),
        literal(1).label("direction"),
        OutboundMessage.id.label("message_id"),
        literal("assistant").label("role"),
        OutboundMessage.body_rendered.label("content"),
    ).where(
        owns_conversation,
        OutboundMessage.tenant_id == tenant_id,
        OutboundMessage.conversation_id == conversation_id,
        OutboundMessage.contact_id == contact_id,
        OutboundMessage.created_at > desde,
        OutboundMessage.kind == "text",
        OutboundMessage.category != "authentication",
        OutboundMessage.body_rendered.is_not(None),
        OutboundMessage.body_rendered != HANDOFF_TEXT,
        OutboundMessage.status.not_in(("failed", "expired", "blocked_by_budget")),
    )
    if exclude_outbound_where is not None:
        outbound = outbound.where(~exclude_outbound_where)

    candidates = union_all(inbound, outbound).subquery()
    newest_first = (
        select(candidates.c.role, candidates.c.content)
        .order_by(
            candidates.c.occurred_at.desc(),
            candidates.c.direction.desc(),
            candidates.c.message_id.desc(),
        )
        .limit(max_messages)
    )
    history: list[dict[str, str]] = []
    used_chars = 0
    for role, content in session.execute(newest_first):
        if used_chars + len(content) > max_chars:
            break
        history.append({"role": role, "content": content})
        used_chars += len(content)
    history.reverse()
    return history
