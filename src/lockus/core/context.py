"""Contexto de correlacion aislado por peticion."""

from contextvars import ContextVar
from uuid import UUID, uuid4

request_id: ContextVar[str] = ContextVar("request_id", default="")


def select_request_id(value: str | None) -> str:
    """Solo se propagan UUID validos; el resto recibe un identificador nuevo."""
    if value is not None and len(value) == 36:
        try:
            UUID(value)
        except ValueError:
            pass
        else:
            return value
    return str(uuid4())
