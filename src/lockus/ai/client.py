"""Responses API adapter and deterministic scripted client."""

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Protocol, cast

from openai import OpenAI
from openai.types.responses import ResponseInputParam

from lockus.core.config import get_settings


@dataclass
class ToolCall:
    call_id: str
    name: str
    arguments: dict[str, object]


@dataclass
class AIResponse:
    text: str = ""
    calls: list[ToolCall] = field(default_factory=list)
    tokens_in: int = 0
    tokens_cached: int = 0
    tokens_out: int = 0


class AIClient(Protocol):
    def respond(self, items: list[dict[str, Any]]) -> AIResponse: ...


class FakeAIClient:
    def __init__(self, responses: list[AIResponse | Exception] | None = None) -> None:
        self.responses = list(responses or [])
        self.inputs: list[list[dict[str, Any]]] = []

    def respond(self, items: list[dict[str, Any]]) -> AIResponse:
        self.inputs.append(list(items))
        if not self.responses:
            return AIResponse(text="No tengo información disponible.")
        response = self.responses.pop(0)
        if isinstance(response, Exception):
            raise response
        return response


class OpenAIResponsesClient:
    def __init__(self) -> None:
        settings = get_settings()
        self.client = OpenAI(api_key=settings.OPENAI_API_KEY, timeout=settings.AI_TIMEOUT_SECONDS)

    def respond(self, items: list[dict[str, Any]]) -> AIResponse:
        settings = get_settings()
        prompt = (Path(__file__).parent / "prompts" / "system_v1.md").read_text(encoding="utf-8")
        tools: Any = []
        for name in ("list_my_units", "get_unit_status", "get_last_position", "get_recent_events"):
            properties: dict[str, object] = (
                {} if name == "list_my_units" else {"unit_ref": {"type": "string"}}
            )
            if name == "get_recent_events":
                properties["limit"] = {"type": "integer", "minimum": 1, "maximum": 10}
            tools.append(
                {
                    "type": "function",
                    "name": name,
                    "description": name,
                    "parameters": {
                        "type": "object",
                        "properties": properties,
                        "required": [] if name == "list_my_units" else ["unit_ref"],
                        "additionalProperties": False,
                    },
                    "strict": False,
                }
            )
        response = self.client.responses.create(
            model=settings.OPENAI_MODEL,
            input=cast(ResponseInputParam, items),
            instructions=prompt,
            tools=tools,
            store=False,
            timeout=settings.AI_TIMEOUT_SECONDS,
        )
        calls = [
            ToolCall(item.call_id, item.name, json.loads(item.arguments))
            for item in response.output
            if item.type == "function_call"
        ]
        usage = response.usage
        return AIResponse(
            text=response.output_text,
            calls=calls,
            tokens_in=usage.input_tokens if usage else 0,
            tokens_cached=usage.input_tokens_details.cached_tokens if usage else 0,
            tokens_out=usage.output_tokens if usage else 0,
        )
