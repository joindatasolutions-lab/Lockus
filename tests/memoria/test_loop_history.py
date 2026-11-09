"""Recent conversational texts precede the current turn without carrying tools over."""

import uuid
from collections.abc import Sequence

import pytest

from lockus.ai.client import AIResponse, FakeAIClient, ToolCall
from lockus.ai.loop import run_loop


def test_history_reaches_client_before_current_message() -> None:
    history = [
        {"role": "user", "content": "Consulta Camion Norte"},
        {"role": "assistant", "content": "Camion Norte esta detenido"},
        {"role": "user", "content": "Gracias"},
    ]
    client = FakeAIClient([AIResponse(text="Consultare su ubicacion", tokens_in=18, tokens_out=4)])
    ids = [uuid.uuid7() for _ in range(3)]

    result = run_loop(client, "Y esa unidad?", *ids, 4, lambda *counts: True, history=history)

    assert client.inputs == [history + [{"role": "user", "content": "Y esa unidad?"}]]
    assert result == ("Consultare su ubicacion", "ok", 18, 0, 4)


@pytest.mark.parametrize("history", [None, [], ()])
def test_empty_or_omitted_history_preserves_existing_behavior(
    history: Sequence[dict[str, str]] | None,
) -> None:
    client = FakeAIClient([AIResponse(text="Respuesta", tokens_in=7, tokens_out=2)])
    ids = [uuid.uuid7() for _ in range(3)]

    if history is None:
        result = run_loop(client, "Hola", *ids, 4, lambda *counts: True)
    else:
        result = run_loop(client, "Hola", *ids, 4, lambda *counts: True, history=history)

    assert client.inputs == [[{"role": "user", "content": "Hola"}]]
    assert result == ("Respuesta", "ok", 7, 0, 2)


def test_tools_stay_in_current_turn_and_history_is_not_mutated(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    history = [
        {"role": "user", "content": "Consulta Camion Norte"},
        {"role": "assistant", "content": "Camion Norte esta detenido"},
    ]
    original = [dict(message) for message in history]
    client = FakeAIClient(
        [
            AIResponse(calls=[ToolCall("current-call", "list_my_units", {})]),
            AIResponse(text="Camion Norte"),
            AIResponse(text="Consultare otra vez"),
        ]
    )
    monkeypatch.setattr("lockus.ai.loop.execute_tool", lambda *args, **kwargs: {"units": []})
    ids = [uuid.uuid7() for _ in range(3)]

    run_loop(client, "Cuales?", *ids, 4, lambda *counts: True, history=history)
    assert client.inputs[0] == original + [{"role": "user", "content": "Cuales?"}]
    assert client.inputs[1][-1]["type"] == "function_call_output"
    assert history == original
    assert client.inputs[0][0] is not history[0]

    run_loop(client, "Y ahora?", *ids, 4, lambda *counts: True, history=history)

    assert client.inputs[2] == original + [{"role": "user", "content": "Y ahora?"}]
    assert history == original
