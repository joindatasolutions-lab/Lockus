import json

from sqlalchemy import select

from lockus.ai.client import AIResponse, FakeAIClient, ToolCall
from lockus.ai.gateway import answer_inbound
from lockus.db.models.ai import AIRun, AIToolExecution
from lockus.db.models.events import OutboundMessage


def test_position_call_and_stale_notice(world):
    db, tenant, customer, contact, unit, conversation, inbound = world
    fake = FakeAIClient(
        [
            AIResponse(
                calls=[ToolCall("call-1", "get_last_position", {"unit_ref": "U1"})], tokens_in=10
            ),
            AIResponse(text="Your unit", tokens_out=4),
        ]
    )
    assert answer_inbound(db, inbound, client=fake) == "Your unit"
    output = fake.inputs[1][-1]
    assert output["type"] == "function_call_output" and output["call_id"] == "call-1"
    data = json.loads(output["output"])
    assert data["stale"] is True and data["data_age_seconds"] >= 1200
    assert data["notice"].startswith("Dato con antigüedad de ")
    db.expire_all()
    run = db.scalar(select(AIRun))
    audit = db.scalar(select(AIToolExecution))
    sent = db.scalar(select(OutboundMessage))
    assert run.status == "ok" and run.tokens_in == 10 and run.tokens_out == 4
    assert audit.authorized and sent.kind == "text" and sent.body_rendered == "Your unit"


def test_inbound_dispatches_with_open_window(world, monkeypatch):
    import uuid
    from datetime import UTC, datetime

    from lockus.db.models.queue import InboxEvent
    from lockus.messaging.inbound import process_meta

    db, tenant, customer, contact, unit, conversation, inbound = world
    fake = FakeAIClient([AIResponse(text="Respuesta sintética")])
    monkeypatch.setattr(
        "lockus.messaging.inbound.answer_inbound",
        lambda session, message: answer_inbound(session, message, client=fake),
    )
    row = InboxEvent(
        id=uuid.uuid7(),
        tenant_id=tenant.id,
        payload={
            "kind": "messages",
            "item": {
                "timestamp": str(int(datetime.now(UTC).timestamp())),
                "from": contact.phone_e164,
                "id": "incoming-2",
                "type": "text",
                "text": {"body": "Donde esta mi unidad"},
            },
        },
    )
    process_meta(row)
    db.expire_all()
    sent = db.scalar(select(OutboundMessage))
    assert sent is not None and sent.body_rendered == "Respuesta sintética" and sent.kind == "text"
    assert len(fake.inputs) == 1


def test_closed_conversation_does_not_dispatch(world, monkeypatch):
    import uuid
    from datetime import UTC, datetime

    from lockus.db.models.queue import InboxEvent
    from lockus.messaging.inbound import process_meta

    db, tenant, customer, contact, unit, conversation, inbound = world
    conversation.status = "closed"
    db.commit()
    fake = FakeAIClient([AIResponse(text="unexpected")])
    monkeypatch.setattr(
        "lockus.messaging.inbound.answer_inbound",
        lambda session, message: answer_inbound(session, message, client=fake),
    )
    row = InboxEvent(
        id=uuid.uuid7(),
        tenant_id=tenant.id,
        payload={
            "kind": "messages",
            "item": {
                "timestamp": str(int(datetime.now(UTC).timestamp())),
                "from": contact.phone_e164,
                "id": "incoming-closed",
                "type": "text",
                "text": {"body": "Donde esta mi unidad"},
            },
        },
    )
    process_meta(row)
    assert fake.inputs == []


def test_new_inbound_reopens_expired_window_and_dispatches(world, monkeypatch):
    import uuid
    from datetime import UTC, datetime, timedelta

    from lockus.db.models.queue import InboxEvent
    from lockus.messaging.inbound import process_meta

    db, tenant, customer, contact, unit, conversation, inbound = world
    conversation.window_expires_at = datetime.now(UTC) - timedelta(seconds=1)
    db.commit()
    fake = FakeAIClient([AIResponse(text="unexpected")])
    monkeypatch.setattr(
        "lockus.messaging.inbound.answer_inbound",
        lambda session, message: answer_inbound(session, message, client=fake),
    )
    row = InboxEvent(
        id=uuid.uuid7(),
        tenant_id=tenant.id,
        payload={
            "kind": "messages",
            "item": {
                "timestamp": str(int(datetime.now(UTC).timestamp())),
                "from": contact.phone_e164,
                "id": "incoming-expired",
                "type": "text",
                "text": {"body": "Donde esta mi unidad"},
            },
        },
    )
    process_meta(row)
    # El mensaje entrante reabre la ventana de 24 h, asi que la respuesta cabe dentro de ella.
    assert len(fake.inputs) == 1


def test_new_conversation_does_not_dispatch(world, monkeypatch):
    import uuid
    from datetime import UTC, datetime

    from lockus.db.models.customers import Contact
    from lockus.db.models.queue import InboxEvent
    from lockus.messaging.inbound import process_meta

    db, tenant, customer, contact, unit, conversation, inbound = world
    other = Contact(tenant_id=tenant.id, full_name="New", phone_e164="+525555555557")
    db.add(other)
    db.commit()
    fake = FakeAIClient([AIResponse(text="unexpected")])
    monkeypatch.setattr(
        "lockus.messaging.inbound.answer_inbound",
        lambda session, message: answer_inbound(session, message, client=fake),
    )
    row = InboxEvent(
        id=uuid.uuid7(),
        tenant_id=tenant.id,
        payload={
            "kind": "messages",
            "item": {
                "timestamp": str(int(datetime.now(UTC).timestamp())),
                "from": other.phone_e164,
                "id": "incoming-new",
                "type": "text",
                "text": {"body": "Donde esta mi unidad"},
            },
        },
    )
    process_meta(row)
    assert fake.inputs == []


def test_reply_wakes_the_messaging_worker(world):
    from lockus.core.config import get_settings
    from lockus.queue.pubsub import get_publisher

    db, tenant, customer, contact, unit, conversation, inbound = world
    publisher = get_publisher()
    before = len(publisher.messages)  # type: ignore[attr-defined]
    answer_inbound(db, inbound, client=FakeAIClient([AIResponse(text="Respuesta")]))
    published = publisher.messages[before:]  # type: ignore[attr-defined]
    topics = [message.topic for message in published]
    assert topics == [get_settings().PUBSUB_TOPIC_OUTBOUND]


def test_unit_ref_accepts_the_authorized_unit_name(world):
    db, tenant, customer, contact, unit, conversation, inbound = world
    fake = FakeAIClient(
        [
            AIResponse(
                calls=[ToolCall("c1", "get_last_position", {"unit_ref": unit.name.upper()})]
            ),
            AIResponse(text="Listo"),
        ]
    )
    answer_inbound(db, inbound, client=fake)
    db.expire_all()
    audit = db.scalar(select(AIToolExecution))
    assert audit.authorized is True


def test_unit_ref_with_an_unknown_name_is_not_authorized(world):
    db, tenant, customer, contact, unit, conversation, inbound = world
    fake = FakeAIClient(
        [
            AIResponse(calls=[ToolCall("c1", "get_last_position", {"unit_ref": "Otra unidad"})]),
            AIResponse(text="No puedo consultarla"),
        ]
    )
    answer_inbound(db, inbound, client=fake)
    db.expire_all()
    assert db.scalar(select(AIToolExecution)).authorized is False
