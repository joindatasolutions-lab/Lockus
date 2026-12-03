"""Logging JSON con redaccion recursiva antes de serializar."""

import logging
import re
import sys
from collections.abc import Callable

import structlog
from structlog.typing import EventDict, WrappedLogger

from lockus.core.context import request_id

_PHONE = re.compile(r"(?<![\w+])\+[1-9][0-9]{6,14}(?![0-9])")
_SECRET_KEYS = (
    "token",
    "secret",
    "password",
    "authorization",
    "api_key",
    "authhash",
    "auth_hash",
    "access_hash",
)
_WIALON_QUERY_SECRET = re.compile(
    r"([?&](?:access_hash|authHash|auth_hash|access_token)=)[^&#\s]*", re.I
)
_BODY_KEYS = {"body", "message", "message_body"}


def mask_phone(phone: str) -> str:
    """Conserva tres caracteres iniciales y cuatro finales del telefono."""
    return phone[:3] + "x" * (len(phone) - 7) + phone[-4:]


def mask_text(value: str) -> str:
    return _PHONE.sub(lambda match: mask_phone(match.group()), value)


def _walk(value: object, transform: Callable[[str], str], *, redact: bool = False) -> object:
    if isinstance(value, dict):
        return {
            str(key): "[REDACTED]"
            if redact
            and (
                any(part in str(key).lower() for part in _SECRET_KEYS)
                or str(key).lower() in _BODY_KEYS
            )
            else _walk(item, transform, redact=redact)
            for key, item in value.items()
        }
    if isinstance(value, (list, tuple)):
        return [_walk(item, transform, redact=redact) for item in value]
    if isinstance(value, str):
        return transform(value)
    if value is None or isinstance(value, (bool, int, float)):
        return value
    # No usar repr de excepciones u objetos que puedan incluir credenciales.
    return "[REDACTED]"


def redact_secrets(_logger: WrappedLogger, _method: str, event_dict: EventDict) -> EventDict:
    for key, value in list(event_dict.items()):
        if any(part in key.lower() for part in _SECRET_KEYS) or key.lower() in _BODY_KEYS:
            event_dict[key] = "[REDACTED]"
        else:
            event_dict[key] = _walk(
                value, lambda text: _WIALON_QUERY_SECRET.sub(r"\1[REDACTED]", text), redact=True
            )
    return event_dict


def mask_phones(_logger: WrappedLogger, _method: str, event_dict: EventDict) -> EventDict:
    for key, value in list(event_dict.items()):
        event_dict[key] = _walk(value, mask_text)
    return event_dict


def _logger_factory(*_args: object) -> structlog.PrintLogger:
    # Resolver stdout al emitir: no retener streams cerrados o capturas anteriores.
    return structlog.PrintLogger(file=sys.stdout)


def configure_logging(service: str, level: str = "INFO") -> None:
    def add_context(_logger: WrappedLogger, _method: str, event: EventDict) -> EventDict:
        event.setdefault("request_id", request_id.get())
        event.setdefault("service", service)
        return event

    structlog.configure(
        processors=[
            structlog.contextvars.merge_contextvars,
            add_context,
            structlog.processors.add_log_level,
            structlog.processors.TimeStamper(fmt="iso", utc=True),
            redact_secrets,
            mask_phones,
            structlog.processors.JSONRenderer(),
        ],
        wrapper_class=structlog.make_filtering_bound_logger(logging.getLevelNamesMapping()[level]),
        logger_factory=_logger_factory,
        cache_logger_on_first_use=False,
    )
