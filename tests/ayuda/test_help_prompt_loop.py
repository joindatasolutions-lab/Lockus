"""Prompt selection, exposed tool contract, and deterministic empty-result handoff."""

import uuid
from pathlib import Path
from types import SimpleNamespace

import pytest
from pydantic import ValidationError

from lockus.ai.client import AIResponse, FakeAIClient, OpenAIResponsesClient, ToolCall
from lockus.ai.handoff import HANDOFF_TEXT
from lockus.ai.loop import run_loop
from lockus.core.config import Settings, get_settings
from tests.support.schema_glossary import schema_columns, schema_names


def test_empty_help_handoff_cannot_use_fake_model_memory(monkeypatch):
    monkeypatch.setattr("lockus.ai.loop.execute_tool", lambda *args, **kwargs: {"items": []})
    fake = FakeAIClient(
        [
            AIResponse(calls=[ToolCall("help", "buscar_ayuda", {"query": "prueba"})], tokens_in=5),
            AIResponse(text="must never run"),
        ]
    )
    ids = [uuid.uuid7() for _ in range(3)]
    assert run_loop(fake, "prueba", *ids, 4, lambda *counts: True) == (
        HANDOFF_TEXT,
        "handoff",
        5,
        0,
        0,
    )
    assert len(fake.inputs) == 1


@pytest.mark.parametrize("version", ["v1", "v2", "v3", "v4"])
def test_client_loads_selected_prompt_and_exposes_help_tool(monkeypatch, version):
    import lockus.ai.client as module

    captured = {}

    def create(**kwargs):
        captured.update(kwargs)
        return SimpleNamespace(output=[], output_text="Synthetic", usage=None)

    monkeypatch.setattr(
        module, "OpenAI", lambda **kwargs: SimpleNamespace(responses=SimpleNamespace(create=create))
    )
    monkeypatch.setattr(get_settings(), "AI_PROMPT_VERSION", version)
    OpenAIResponsesClient().respond([])
    expected = (Path(module.__file__).parent / "prompts" / f"system_{version}.md").read_text(
        encoding="utf-8"
    )
    assert captured["instructions"] == expected
    tool = next(tool for tool in captured["tools"] if tool["name"] == "buscar_ayuda")
    assert tool["parameters"]["required"] == ["query"]
    assert "fuente" in tool["description"]
    assert captured["store"] is False
    if version in {"v2", "v3", "v4"}:
        assert all(
            rule in expected
            for rule in ("buscar_ayuda", HANDOFF_TEXT, "memoria", "needs_human", "URLs internas")
        )


@pytest.mark.parametrize("version", ["../v1", "v2/../../v1", "v9", "/tmp/prompt"])
def test_invalid_prompt_versions_cannot_select_paths(version):
    with pytest.raises(ValidationError):
        Settings(_env_file=None, AI_PROMPT_VERSION=version)


def test_help_glossary_matches_model_including_constraint_and_index_names():
    from lockus.db.models.ayuda import HelpArticle

    table, columns = schema_columns("help_articles")
    model = HelpArticle.__table__
    assert table == model.name
    assert set(columns.values()) == set(model.columns.keys())
    expected = {
        name.split(".")[1]
        for name in schema_names("restriccion").values()
        if name.startswith(f"{table}.")
    }
    assert {str(constraint.name) for constraint in model.constraints} == expected
    assert {str(index.name) for index in model.indexes} == {"idx_articulos_ayuda_busqueda"}
    obligatory = {
        name.split(".")[1]
        for name in schema_names("obligatorio").values()
        if name.startswith(f"{table}.")
    }
    assert obligatory == {
        f"ob_{table}_{column.name}" for column in model.columns if not column.nullable
    }
