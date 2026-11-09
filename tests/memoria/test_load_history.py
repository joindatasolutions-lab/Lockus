"""History uses existing messages and never crosses identity/session boundaries."""

from uuid import UUID

import pytest

from lockus.ai.handoff import HANDOFF_TEXT
from lockus.ai.memory import load_history
from lockus.db.models.events import OutboundMessage
from tests.memoria.conftest import MemoryWorld


def history(world: MemoryWorld, **overrides: object) -> list[dict[str, str]]:
    return load_history(
        **{
            "session": world.db,
            "tenant_id": world.conversation.tenant_id,
            "conversation_id": world.conversation.id,
            "contact_id": world.conversation.contact_id,
            "desde": world.since,
            "max_messages": 10,
            "max_chars": 4000,
            **overrides,
        }
    )


def test_history_orders_both_directions_and_excludes_current(memory_world: MemoryWorld):
    world = memory_world
    current = world.inbound("current", 4)
    world.outbound("answer", 2)
    world.inbound("question", 1)
    assert history(world, exclude_inbound_id=current.id) == [
        {"role": "user", "content": "question"},
        {"role": "assistant", "content": "answer"},
    ]


def test_equal_timestamps_have_repeatable_uuid_and_role_order(memory_world: MemoryWorld):
    world = memory_world
    world.outbound("assistant", id=UUID(int=1))
    world.inbound("second", id=UUID(int=3))
    world.inbound("first", id=UUID(int=2))
    expected = [
        {"role": "user", "content": "first"},
        {"role": "user", "content": "second"},
        {"role": "assistant", "content": "assistant"},
    ]
    assert history(world) == history(world) == expected
    assert history(world, max_messages=2) == expected[1:]


def test_history_is_strictly_after_boundary(memory_world: MemoryWorld):
    world = memory_world
    for seconds in (-1, 0):
        world.inbound("old inbound", seconds)
        world.outbound("old outbound", seconds)
    world.inbound("new inbound", 1)
    world.outbound("new outbound", 2)
    assert [item["content"] for item in history(world)] == ["new inbound", "new outbound"]


def test_filters_message_tenant_conversation_and_contact(memory_world: MemoryWorld):
    world = memory_world
    world.inbound("mine")
    world.outbound("my answer", 2)
    for conversation in (world.other_conversation, world.foreign_conversation):
        values = {
            "tenant_id": conversation.tenant_id,
            "conversation_id": conversation.id,
            "contact_id": conversation.contact_id,
        }
        world.inbound("other conversation", **values)
        world.outbound("other answer", **values)
    # Existing FKs allow a different contact on a message in this conversation.
    world.inbound("wrong contact", contact_id=world.other_conversation.contact_id)
    world.outbound("wrong recipient", contact_id=world.other_conversation.contact_id)
    assert [item["content"] for item in history(world)] == ["mine", "my answer"]
    assert history(world, tenant_id=world.foreign_conversation.tenant_id) == []


def test_validates_conversation_owner_even_when_message_contact_matches(
    memory_world: MemoryWorld,
):
    world = memory_world
    wrong_contact = world.other_conversation.contact_id
    world.inbound("inconsistent owner", contact_id=wrong_contact)
    world.outbound("inconsistent recipient", contact_id=wrong_contact)
    assert history(world, contact_id=wrong_contact) == []


def test_plain_text_only_and_no_handoff_or_authentication(memory_world: MemoryWorld):
    world = memory_world
    world.inbound(None)
    world.inbound("image caption", msg_type="image")
    world.inbound('{"tool_result": "obsolete"}', msg_type="tool_result")
    world.inbound(HANDOFF_TEXT)
    world.outbound("template", kind="template")
    world.outbound(HANDOFF_TEXT)
    world.outbound("synthetic access reply", category="authentication")
    world.inbound("plain text", 2)
    assert history(world) == [{"role": "user", "content": "plain text"}]


@pytest.mark.parametrize("status", ["failed", "expired", "blocked_by_budget"])
def test_omits_unsuccessful_sends(memory_world: MemoryWorld, status: str):
    world = memory_world
    world.outbound("excluded", status=status)
    assert history(world) == []


@pytest.mark.parametrize("status", ["queued", "sending", "sent", "delivered", "read"])
def test_keeps_other_send_statuses(memory_world: MemoryWorld, status: str):
    world = memory_world
    world.outbound("retained", status=status)
    assert history(world) == [{"role": "assistant", "content": "retained"}]


def test_injected_sql_excludes_access_replies_without_matching_text(memory_world: MemoryWorld):
    world = memory_world
    excluded = world.outbound("same text", 1)
    world.outbound("same text", 2)
    assert history(world, exclude_outbound_where=OutboundMessage.id == excluded.id) == [
        {"role": "assistant", "content": "same text"}
    ]


def test_message_and_character_caps_drop_oldest_whole_messages(memory_world: MemoryWorld):
    world = memory_world
    world.inbound("old", 1)
    world.outbound("é🚚", 2)
    world.inbound("new", 3)
    expected = [
        {"role": "assistant", "content": "é🚚"},
        {"role": "user", "content": "new"},
    ]
    assert history(world, max_messages=2) == expected
    assert history(world, max_chars=5) == expected
    assert history(world, max_messages=2, max_chars=3) == expected[1:]


def test_long_message_does_not_get_split_or_leave_an_older_gap(memory_world: MemoryWorld):
    world = memory_world
    world.inbound("old", 1)
    world.outbound("too long for budget", 2)
    world.inbound("new", 3)
    assert history(world, max_chars=6) == [{"role": "user", "content": "new"}]
    world.inbound("newest is also too long", 4)
    assert history(world, max_chars=6) == []


@pytest.mark.parametrize("max_messages,max_chars", [(0, 10), (-1, 10), (10, 0), (10, -1)])
def test_nonpositive_limits_produce_empty_history(
    memory_world: MemoryWorld, max_messages: int, max_chars: int
):
    world = memory_world
    world.inbound("text")
    assert history(world, max_messages=max_messages, max_chars=max_chars) == []


def test_conversation_without_messages_has_empty_history(memory_world: MemoryWorld):
    assert history(memory_world) == []
