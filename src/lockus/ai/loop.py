"""Bounded tool loop."""

import json
import uuid
from collections.abc import Callable, Sequence
from typing import Any

from lockus.ai.client import AIClient
from lockus.ai.handoff import HANDOFF_TEXT
from lockus.ai.tools import execute_tool
from lockus.domain.hardware.search import NO_MATCH_NOTICE


def run_loop(
    client: AIClient,
    text: str,
    tenant_id: uuid.UUID,
    contact_id: uuid.UUID,
    run_id: uuid.UUID,
    max_iterations: int,
    budget_allows: Callable[[int, int, int], bool],
    history: Sequence[dict[str, str]] = (),
    *,
    access_id: uuid.UUID | None = None,
) -> tuple[str, str, int, int, int]:
    items: list[dict[str, Any]] = [dict(message) for message in history]
    items.append({"role": "user", "content": text})
    tokens_in = tokens_cached = tokens_out = 0
    for iteration in range(max_iterations + 1):
        try:
            allowed = budget_allows(tokens_in, tokens_cached, tokens_out)
        except Exception:
            return HANDOFF_TEXT, "error", tokens_in, tokens_cached, tokens_out
        if not allowed:
            return HANDOFF_TEXT, "blocked_by_budget", tokens_in, tokens_cached, tokens_out
        try:
            response = client.respond(items)
        except Exception:
            return HANDOFF_TEXT, "error", tokens_in, tokens_cached, tokens_out
        tokens_in += response.tokens_in
        tokens_cached += response.tokens_cached
        tokens_out += response.tokens_out
        if not response.calls:
            return response.text, "ok", tokens_in, tokens_cached, tokens_out
        for call in response.calls:
            items.append(
                {
                    "type": "function_call",
                    "call_id": call.call_id,
                    "name": call.name,
                    "arguments": json.dumps(call.arguments),
                }
            )
            try:
                result = execute_tool(
                    tenant_id,
                    contact_id,
                    run_id,
                    call.name,
                    call.arguments,
                    execute=iteration < max_iterations,
                    access_id=access_id,
                )
            except Exception:
                return HANDOFF_TEXT, "error", tokens_in, tokens_cached, tokens_out
            if call.name == "buscar_ayuda" and not result.get("items"):
                return HANDOFF_TEXT, "handoff", tokens_in, tokens_cached, tokens_out
            if (
                call.name == "buscar_hardware"
                and result.get("items") == []
                and result.get("aviso") == NO_MATCH_NOTICE
            ):
                return NO_MATCH_NOTICE, "ok", tokens_in, tokens_cached, tokens_out
            items.append(
                {
                    "type": "function_call_output",
                    "call_id": call.call_id,
                    "output": json.dumps(result, ensure_ascii=False),
                }
            )
        if iteration == max_iterations:
            return HANDOFF_TEXT, "handoff", tokens_in, tokens_cached, tokens_out
    return HANDOFF_TEXT, "handoff", tokens_in, tokens_cached, tokens_out
