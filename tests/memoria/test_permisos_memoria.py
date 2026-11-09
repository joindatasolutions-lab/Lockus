"""Remembering a unit never replaces a fresh authorization decision."""

import json
from datetime import UTC, datetime
from uuid import uuid7

from sqlalchemy import select

from lockus.ai.client import AIResponse, FakeAIClient, ToolCall
from lockus.ai.gateway import answer_inbound
from lockus.db.models.ai import AIToolExecution
from lockus.db.models.customers import UnitAccessGrant
from lockus.db.models.messaging import InboundMessage


def test_revoked_grant_is_denied_even_when_prior_turn_mentions_unit(world) -> None:
    db, tenant, _customer, contact, unit, conversation, first = world
    first.body = f"Consulta {unit.name}"
    db.commit()
    client = FakeAIClient(
        [
            AIResponse(calls=[ToolCall("first", "get_last_position", {"unit_ref": unit.name})]),
            AIResponse(text=f"La unidad {unit.name} esta detenida"),
            AIResponse(calls=[ToolCall("second", "get_last_position", {"unit_ref": unit.name})]),
            AIResponse(text="No puedo consultar esa unidad"),
        ]
    )
    answer_inbound(db, first, client=client)
    assert json.loads(client.inputs[1][-1]["output"])["data"]["address"] == "Secret location"
    db.expire_all()
    grant = db.scalar(select(UnitAccessGrant).where(UnitAccessGrant.contact_id == contact.id))
    assert grant is not None
    grant.revoked_at = datetime.now(UTC)
    current = InboundMessage(
        tenant_id=tenant.id,
        conversation_id=conversation.id,
        contact_id=contact.id,
        wamid=f"memory-revoked:{uuid7()}",
        msg_type="text",
        body="Y ahora donde esta esa unidad?",
        received_at=datetime.now(UTC),
    )
    db.add(current)
    db.commit()

    answer_inbound(db, current, client=client)

    assert client.inputs[2] == [
        {"role": "user", "content": first.body},
        {"role": "assistant", "content": f"La unidad {unit.name} esta detenida"},
        {"role": "user", "content": current.body},
    ]
    assert all(set(item) == {"role", "content"} for item in client.inputs[2])
    assert json.loads(client.inputs[3][-1]["output"]) == {"error": "not_authorized"}
    db.expire_all()
    executions = db.scalars(select(AIToolExecution).order_by(AIToolExecution.created_at)).all()
    assert [execution.authorized for execution in executions] == [True, False]
    assert executions[-1].run_id == current.ai_run_id
    assert executions[-1].result_summary == "not_authorized"
