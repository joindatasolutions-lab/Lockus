"""Responses API adapter and deterministic scripted client."""

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Protocol, cast

from openai import OpenAI
from openai.types.responses import ResponseInputParam

from lockus.core.config import get_settings
from lockus.domain.hardware.search import NO_MATCH_NOTICE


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
        version = settings.AI_PROMPT_VERSION
        if version not in {"v1", "v2", "v3", "v4"}:
            raise ValueError("invalid_ai_prompt_version")
        prompt = (Path(__file__).parent / "prompts" / f"system_{version}.md").read_text(
            encoding="utf-8"
        )
        tools: Any = []
        descriptions = {
            "list_my_units": "Unidades a las que el contacto tiene acceso, con su referencia.",
            "get_unit_status": "Estado mas reciente de una unidad autorizada y su antiguedad.",
            "get_last_position": "Ultima ubicacion y velocidad conocidas de una unidad autorizada.",
            "get_recent_events": "Ultimos eventos (maximo 10) de una unidad autorizada.",
        }
        unit_ref_help = (
            "Referencia de la unidad (U1, U2...) o su nombre exacto, segun list_my_units."
        )
        for name in ("list_my_units", "get_unit_status", "get_last_position", "get_recent_events"):
            properties: dict[str, object] = (
                {}
                if name == "list_my_units"
                else {"unit_ref": {"type": "string", "description": unit_ref_help}}
            )
            if name == "get_recent_events":
                properties["limit"] = {"type": "integer", "minimum": 1, "maximum": 10}
            tools.append(
                {
                    "type": "function",
                    "name": name,
                    "description": descriptions[name],
                    "parameters": {
                        "type": "object",
                        "properties": properties,
                        "required": [] if name == "list_my_units" else ["unit_ref"],
                        "additionalProperties": False,
                    },
                    "strict": False,
                }
            )
        tools.append(
            {
                "type": "function",
                "name": "buscar_ayuda",
                "description": (
                    "Busca ayuda curada sobre Wialon, funcionalidades, configuracion y preguntas "
                    "frecuentes para contactos. Usa solo estos resultados y cita su fuente; "
                    "si no hay resultados, deriva a una persona. No consulta configuracion real."
                ),
                "parameters": {
                    "type": "object",
                    "properties": {"query": {"type": "string", "minLength": 1, "maxLength": 300}},
                    "required": ["query"],
                    "additionalProperties": False,
                },
                "strict": False,
            }
        )
        tools.append(
            {
                "type": "function",
                "name": "buscar_hardware",
                "description": (
                    "Usa esta herramienta para preguntas sobre si un modelo GPS o cámara funciona "
                    "con Wialon. Busca el modelo exacto o solo el fabricante (total indica cuántos "
                    "modelos existen; items muestra hasta 3 y modelos lista los nombres). Si piden "
                    "la "
                    'lista general de equipos compatibles, usa query "lista": devuelve los '
                    "fabricantes y cuántos modelos hay de cada uno; compártelos y aclara que es "
                    "un listado parcial. Usa solo los resultados. Si estado_revision es "
                    "pendiente_revision, di que el registro está pendiente de revisión. NUNCA "
                    "inventes IP, puerto, APN, comandos, sensores ni características. Si no hay "
                    "resultados, responde exactamente: " + NO_MATCH_NOTICE
                ),
                "parameters": {
                    "type": "object",
                    "properties": {"query": {"type": "string", "minLength": 1, "maxLength": 300}},
                    "required": ["query"],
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
