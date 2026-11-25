"""Tool registration, bounded execution and deterministic safe absence answer."""

import uuid
from types import SimpleNamespace

import pytest

from lockus.ai.client import AIResponse, FakeAIClient, OpenAIResponsesClient, ToolCall
from lockus.ai.handoff import HANDOFF_TEXT
from lockus.ai.loop import run_loop
from lockus.domain.hardware.search import NO_MATCH_NOTICE


def test_hardware_registered_with_query_schema_and_spanish_rules(monkeypatch):
    import lockus.ai.client as module

    captured = {}

    def create(**kwargs):
        captured.update(kwargs)
        return SimpleNamespace(output=[], output_text="Synthetic", usage=None)

    monkeypatch.setattr(
        module, "OpenAI", lambda **kwargs: SimpleNamespace(responses=SimpleNamespace(create=create))
    )
    OpenAIResponsesClient().respond([])
    tools = captured["tools"]
    assert {tool["name"] for tool in tools} == {
        "list_my_units",
        "get_unit_status",
        "get_last_position",
        "get_recent_events",
        "buscar_ayuda",
        "buscar_hardware",
    }
    tool = next(tool for tool in tools if tool["name"] == "buscar_hardware")
    assert tool["parameters"] == {
        "type": "object",
        "properties": {"query": {"type": "string", "minLength": 1, "maxLength": 300}},
        "required": ["query"],
        "additionalProperties": False,
    }
    assert NO_MATCH_NOTICE in tool["description"]
    for rule in [
        "GPS",
        "cámara",
        "Wialon",
        "pendiente_revision",
        "pendiente de revisión",
        "IP",
        "puerto",
        "APN",
        "comandos",
        "sensores",
        "características",
        "lista",
        "listado parcial",
    ]:
        assert rule in tool["description"]


@pytest.mark.db
def test_hardware_absence_never_uses_model_incompatibility_claim(hardware_world):
    _, tenant, contact, run = hardware_world
    fake = FakeAIClient(
        [
            AIResponse(
                calls=[ToolCall("hw", "buscar_hardware", {"query": "MISSING"})], tokens_in=5
            ),
            AIResponse(text="Ese modelo es incompatible con Wialon."),
        ]
    )
    result = run_loop(fake, "MISSING", tenant.id, contact.id, run.id, 4, lambda *counts: True)
    assert result == (NO_MATCH_NOTICE, "ok", 5, 0, 0)
    assert len(fake.inputs) == 1


@pytest.mark.db
def test_hardware_loop_limit_denies_and_audits(hardware_world):
    from sqlalchemy import select

    from lockus.db.models.ai import AIToolExecution

    db, tenant, contact, run = hardware_world
    fake = FakeAIClient(
        [
            AIResponse(calls=[ToolCall("hw", "buscar_hardware", {"query": "FMB920"})]),
        ]
    )
    result = run_loop(fake, "FMB920", tenant.id, contact.id, run.id, 0, lambda *counts: True)
    assert result[0:2] == (HANDOFF_TEXT, "handoff")
    audit = db.scalar(select(AIToolExecution))
    assert not audit.authorized and audit.result_summary == "not_authorized"


def test_hardware_budget_denial_never_calls_tools(monkeypatch):
    def forbidden(*args, **kwargs):
        raise AssertionError("No tools allowed beyond budget")

    monkeypatch.setattr("lockus.ai.loop.execute_tool", forbidden)
    fake = FakeAIClient(
        [
            AIResponse(calls=[ToolCall("hw", "buscar_hardware", {"query": "FMB920"})]),
        ]
    )
    ids = [uuid.uuid7() for _ in range(3)]
    assert run_loop(fake, "FMB920", *ids, 4, lambda *counts: False)[1] == "blocked_by_budget"
    assert fake.inputs == []
