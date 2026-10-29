import pytest
from sqlalchemy import select, text
from sqlalchemy.exc import DBAPIError

from lockus.ai.client import AIResponse, FakeAIClient
from lockus.ai.gateway import answer_inbound
from lockus.ai.handoff import HANDOFF_TEXT
from lockus.db.models.ai import AIRun
from lockus.db.models.messaging import Conversation
from lockus.db.session import session_scope


@pytest.mark.parametrize("error", [TimeoutError(), RuntimeError("api")])
def test_failure_hands_off(world, error):
    db, tenant, customer, contact, unit, conversation, inbound = world
    assert answer_inbound(db, inbound, client=FakeAIClient([error])) == HANDOFF_TEXT
    db.expire_all()
    assert db.scalar(select(AIRun)).status == "error"
    assert db.get(Conversation, conversation.id).needs_human


def test_transaction_rejects_write(world):
    with pytest.raises(DBAPIError), session_scope() as db:
        db.execute(text("SET TRANSACTION READ ONLY"))
        db.execute(text("UPDATE organizaciones SET nombre = 'wrong'"))


def test_tool_write_fails_and_is_audited(world, monkeypatch):
    from lockus.ai.client import ToolCall
    from lockus.db.models.ai import AIToolExecution

    db, tenant, customer, contact, unit, conversation, inbound = world

    def attempted_write(session, contact, unit):
        session.execute(text("UPDATE organizaciones SET nombre = 'wrong'"))
        return True

    monkeypatch.setattr("lockus.ai.tools.authorize_unit_access", attempted_write)
    fake = FakeAIClient(
        [AIResponse(calls=[ToolCall("c", "get_last_position", {"unit_ref": "U1"})])]
    )
    assert answer_inbound(db, inbound, client=fake) == HANDOFF_TEXT
    db.expire_all()
    audit = db.scalar(select(AIToolExecution))
    assert audit is not None and not audit.authorized
    assert db.scalar(select(AIRun)).status == "error"


def test_loop_limit_hands_off(world, monkeypatch):
    from lockus.ai.client import ToolCall
    from lockus.core.config import get_settings
    from lockus.db.models.ai import AIToolExecution

    db, tenant, customer, contact, unit, conversation, inbound = world
    monkeypatch.setattr(get_settings(), "AI_MAX_TOOL_ITERATIONS", 1)
    fake = FakeAIClient(
        [
            AIResponse(calls=[ToolCall("a", "list_my_units", {})]),
            AIResponse(calls=[ToolCall("b", "list_my_units", {})]),
        ]
    )
    assert answer_inbound(db, inbound, client=fake) == HANDOFF_TEXT
    db.expire_all()
    assert db.scalar(select(AIRun)).status == "handoff"
    assert db.get(Conversation, conversation.id).needs_human
    assert len(db.scalars(select(AIToolExecution)).all()) == 2
