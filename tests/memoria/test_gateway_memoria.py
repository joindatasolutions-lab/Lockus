"""History reaches the model through the authenticated inbound pipeline."""

from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from lockus.ai.client import AIResponse, FakeAIClient
from lockus.ai.gateway import answer_inbound
from lockus.ai.handoff import HANDOFF_TEXT
from lockus.core.config import get_settings
from lockus.db.models.ai import AIRun
from lockus.db.models.customers import ConsentRecord, Contact
from lockus.db.models.events import OutboundMessage
from lockus.db.models.messaging import InboundMessage
from lockus.db.models.queue import OutboxEvent
from lockus.messaging.access import TEXTS
from lockus.messaging.access_sessions import start_session
from lockus.messaging.inbound import process_meta
from tests.memoria.gateway_support import GatewayWorld


def attach_client(monkeypatch: pytest.MonkeyPatch, fake: FakeAIClient) -> None:
    monkeypatch.setattr(
        "lockus.messaging.inbound.answer_inbound",
        lambda db, message: answer_inbound(db, message, client=fake),
    )


@pytest.mark.parametrize(
    "message_cap,char_cap,expected",
    [(2, 4000, ["é🚚", "new"]), (10, 5, ["é🚚", "new"]), (2, 3, ["new"])],
)
def test_gateway_passes_chronological_history_with_both_caps(
    gateway_world: GatewayWorld,
    monkeypatch: pytest.MonkeyPatch,
    message_cap: int,
    char_cap: int,
    expected: list[str],
) -> None:
    world = gateway_world.memory
    world.inbound("old", 1)
    world.outbound("é🚚", 2)
    world.inbound("new", 3)
    world.db.commit()
    monkeypatch.setattr(get_settings(), "AI_MAX_HISTORY_MESSAGES", message_cap)
    monkeypatch.setattr(get_settings(), "AI_MAX_HISTORY_CHARS", char_cap)
    fake = FakeAIClient([AIResponse(text="Respuesta")])
    attach_client(monkeypatch, fake)

    gateway_world.send("Ahora")

    history = fake.inputs[0][:-1]
    assert [item["content"] for item in history] == expected
    assert len(history) <= message_cap
    assert sum(len(item["content"]) for item in history) <= char_cap
    assert fake.inputs[0][-1] == {"role": "user", "content": "Ahora"}


@pytest.mark.parametrize("reset", ["new", "expired", "SALIR"])
def test_session_boundaries_never_reuse_prior_messages(
    gateway_world: GatewayWorld, monkeypatch: pytest.MonkeyPatch, reset: str
) -> None:
    world = gateway_world.memory
    world.inbound("Old private question", 1)
    world.outbound("Old private answer", 2)
    world.db.commit()
    fake = FakeAIClient([AIResponse(text="Respuesta")])
    attach_client(monkeypatch, fake)
    if reset == "expired":
        gateway_world.access.expires_at = datetime.now(UTC) - timedelta(seconds=1)
        world.db.commit()
        gateway_world.send("Un mensaje sin sesion")
        assert fake.inputs == []
    elif reset == "SALIR":
        gateway_world.send(" SALIR ")
        assert fake.inputs == []
        gateway_world.send("Un mensaje sin sesion")
        assert fake.inputs == []
    contact = world.db.get(Contact, world.conversation.contact_id)
    assert contact is not None
    start_session(world.db, contact, gateway_world.access.phone_e164, datetime.now(UTC))
    world.db.commit()

    gateway_world.send("Consulta nueva")

    assert fake.inputs == [[{"role": "user", "content": "Consulta nueva"}]]


@pytest.mark.parametrize("command", ["NUEVA", " nueva ", "  NuEvA  "])
def test_nueva_resets_memory_without_an_ai_run_and_uses_normal_session_reply(
    gateway_world: GatewayWorld, monkeypatch: pytest.MonkeyPatch, command: str
) -> None:
    world = gateway_world.memory
    world.inbound("Old private question", 1)
    world.outbound("Old private answer", 2)
    # The authenticated sender can differ from the contact's administrative number.
    gateway_world.access.phone_e164 = "+525555559999"
    world.db.commit()
    fake = FakeAIClient([AIResponse(text="Respuesta")])
    attach_client(monkeypatch, fake)
    before = datetime.now(UTC)

    row = gateway_world.send(command)

    assert fake.inputs == []
    assert world.db.scalar(select(func.count()).select_from(AIRun)) == 0
    assert world.conversation.memory_since is not None
    assert world.conversation.memory_since >= before
    assert world.db.scalar(select(InboundMessage.id).where(InboundMessage.body == command)) is None
    reply = world.db.scalar(
        select(OutboundMessage).where(OutboundMessage.body_rendered == TEXTS["new_topic"])
    )
    assert reply is not None
    assert reply.authentication is False and reply.category == "service" and reply.kind == "text"
    assert reply.destination_phone_e164 == gateway_world.access.phone_e164
    assert reply.conversation_id == world.conversation.id
    assert (
        world.db.scalar(
            select(OutboxEvent.id).where(
                OutboxEvent.payload["outbound_message_id"].as_string() == str(reply.id)
            )
        )
        is not None
    )
    assert row.payload == {"kind": "messages", "item": "***"}
    boundary = world.conversation.memory_since
    process_meta(row)
    world.db.expire_all()
    assert world.conversation.memory_since == boundary
    assert (
        world.db.scalar(
            select(func.count())
            .select_from(OutboundMessage)
            .where(OutboundMessage.body_rendered == TEXTS["new_topic"])
        )
        == 1
    )

    gateway_world.send("Tema siguiente")

    assert fake.inputs[0][-1] == {"role": "user", "content": "Tema siguiente"}
    contents = [item["content"] for item in fake.inputs[0]]
    assert "Old private question" not in contents and "Old private answer" not in contents
    assert command not in contents


@pytest.mark.parametrize("denial", ["expired_session", "opt_out"])
def test_nueva_requires_session_and_queues_no_normal_reply_without_consent(
    gateway_world: GatewayWorld, monkeypatch: pytest.MonkeyPatch, denial: str
) -> None:
    world = gateway_world.memory
    if denial == "expired_session":
        gateway_world.access.expires_at = datetime.now(UTC) - timedelta(seconds=1)
    else:
        world.db.add(
            ConsentRecord(
                tenant_id=world.conversation.tenant_id,
                contact_id=world.conversation.contact_id,
                decision="opt_out",
                source="admin_import",
                occurred_at=datetime.now(UTC),
            )
        )
    world.db.commit()
    fake = FakeAIClient([AIResponse(text="Unexpected")])
    attach_client(monkeypatch, fake)

    gateway_world.send("NUEVA")

    assert fake.inputs == []
    assert world.db.scalar(select(func.count()).select_from(AIRun)) == 0
    assert (
        world.db.scalar(
            select(OutboundMessage.id).where(OutboundMessage.body_rendered == TEXTS["new_topic"])
        )
        is None
    )
    if denial == "expired_session":
        assert world.conversation.memory_since is None


@pytest.mark.parametrize("failure", ["runtime", "sql"])
def test_gateway_falls_back_without_losing_or_logging_current_message(
    gateway_world: GatewayWorld,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    failure: str,
) -> None:
    world = gateway_world.memory
    world.inbound("Historical secret", 1)
    world.db.commit()
    fake = FakeAIClient([AIResponse(text="Respuesta conservada")])
    attach_client(monkeypatch, fake)

    def fail(db: Session, *args: object, **kwargs: object) -> None:
        if failure == "sql":
            db.execute(text("SELECT 1 / 0"))
        raise RuntimeError("Historical secret and current private body")

    monkeypatch.setattr("lockus.ai.gateway.load_history", fail)
    gateway_world.send("Current private body")

    assert fake.inputs == [[{"role": "user", "content": "Current private body"}]]
    saved = world.db.scalar(
        select(InboundMessage).where(InboundMessage.body == "Current private body")
    )
    assert saved is not None and saved.ai_run_id is not None
    assert world.db.get(AIRun, saved.ai_run_id).status == "ok"
    assert (
        world.db.scalar(
            select(OutboundMessage.id).where(
                OutboundMessage.body_rendered == "Respuesta conservada"
            )
        )
        is not None
    )
    captured = capsys.readouterr()
    assert "ai_history_load_failed" in captured.out + captured.err
    assert "Historical secret" not in captured.out + captured.err
    assert "Current private body" not in captured.out + captured.err


def test_gateway_isolates_tenant_and_contact_end_to_end(
    gateway_world: GatewayWorld, monkeypatch: pytest.MonkeyPatch
) -> None:
    world = gateway_world.memory
    conversations = [world.conversation, world.other_conversation, world.foreign_conversation]
    for index, conversation in enumerate(conversations):
        world.inbound(
            f"Private history {index}",
            tenant_id=conversation.tenant_id,
            conversation_id=conversation.id,
            contact_id=conversation.contact_id,
        )
    world.db.commit()
    fake = FakeAIClient(
        [AIResponse(text=f"Response {index}") for index in range(len(conversations))]
    )
    attach_client(monkeypatch, fake)

    for index, conversation in enumerate(conversations):
        gateway_world.send(f"Question {index}", conversation)
        assert fake.inputs[index] == [
            {"role": "user", "content": f"Private history {index}"},
            {"role": "user", "content": f"Question {index}"},
        ]


def test_gateway_excludes_access_handoff_failed_blocked_and_nontext_results(
    gateway_world: GatewayWorld, monkeypatch: pytest.MonkeyPatch
) -> None:
    world = gateway_world.memory
    world.outbound("Access confirmation", authentication=True)
    world.outbound("Legacy authentication", category="authentication")
    world.outbound(HANDOFF_TEXT)
    for status in ("failed", "expired", "blocked_by_budget"):
        world.outbound(f"Unsent {status}", status=status)
    world.inbound("Obsolete tool result", msg_type="tool_result")
    world.outbound("Template", kind="template")
    world.inbound("Retained question", 2)
    world.outbound("Retained answer", 3)
    world.db.commit()
    fake = FakeAIClient([AIResponse(text="Respuesta")])
    attach_client(monkeypatch, fake)

    gateway_world.send("Current")

    assert fake.inputs == [
        [
            {"role": "user", "content": "Retained question"},
            {"role": "assistant", "content": "Retained answer"},
            {"role": "user", "content": "Current"},
        ]
    ]
