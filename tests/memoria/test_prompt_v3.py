"""The memory prompt is loaded by the adapter without changing cost assumptions."""

import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from lockus.ai.client import OpenAIResponsesClient
from lockus.cli import main
from lockus.core.config import Settings, get_settings


def test_default_v4_loads_conversational_prompt_with_memory(monkeypatch):
    import lockus.ai.client as module

    monkeypatch.delenv("AI_PROMPT_VERSION", raising=False)
    monkeypatch.delenv("AI_MAX_HISTORY_MESSAGES", raising=False)
    monkeypatch.delenv("AI_MAX_HISTORY_CHARS", raising=False)
    defaults = Settings(_env_file=None)
    assert defaults.AI_PROMPT_VERSION == "v4"
    assert defaults.AI_MAX_HISTORY_MESSAGES == 10
    assert defaults.AI_MAX_HISTORY_CHARS == 4000
    monkeypatch.setattr(get_settings(), "AI_PROMPT_VERSION", defaults.AI_PROMPT_VERSION)
    captured = {}

    def create(**kwargs):
        captured.update(kwargs)
        return SimpleNamespace(output=[], output_text="Respuesta sintética.", usage=None)

    monkeypatch.setattr(
        module, "OpenAI", lambda **kwargs: SimpleNamespace(responses=SimpleNamespace(create=create))
    )
    OpenAIResponsesClient().respond([{"role": "user", "content": "¿Y esa unidad?"}])
    prompt = (Path(module.__file__).parent / "prompts" / "system_v4.md").read_text(encoding="utf-8")
    assert captured["instructions"] == prompt
    assert "historial reciente" in prompt
    assert "SIEMPRE se vuelven a pedir a las herramientas" in prompt
    assert "nombre de la unidad, nunca los alias" in prompt
    assert "Cómo conversar:" in prompt


def test_v4_preserves_v3_rules_word_for_word():
    import lockus.ai.client as module

    prompts = Path(module.__file__).parent / "prompts"
    v3 = (prompts / "system_v3.md").read_text(encoding="utf-8").splitlines()
    v4 = (prompts / "system_v4.md").read_text(encoding="utf-8").splitlines()

    assert v4[1 : len(v3)] == v3[1:]


@pytest.mark.parametrize(
    ("scenario", "expected_usd"), [("0.1x", "10.10"), ("1x", "101.00"), ("10x", "1010.00")]
)
def test_cost_model_figures_unchanged(scenario, expected_usd, capsys):
    assert main(["cost-model", "--scenario", scenario]) == 0
    assert json.loads(capsys.readouterr().out)["ai_usd"] == expected_usd
