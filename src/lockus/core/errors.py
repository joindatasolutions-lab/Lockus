"""Respuestas de error publicas sin entradas, trazas ni secretos."""

from collections.abc import Mapping
from http import HTTPStatus

import structlog
from fastapi import Request
from fastapi.exceptions import RequestValidationError
from sqlalchemy.exc import IntegrityError
from starlette.exceptions import HTTPException
from starlette.responses import JSONResponse

from lockus.core.context import select_request_id
from lockus.core.logging import mask_text
from lockus.core.problems import Problem


def integrity_error(request: Request, exc: Exception) -> JSONResponse:
    assert isinstance(exc, IntegrityError)
    return problem_response(
        request, 409, "conflict", "Conflict", "La operacion entra en conflicto."
    )


def account_error(request: Request, exc: Exception) -> JSONResponse:
    assert isinstance(exc, Problem)
    return problem_response(
        request,
        exc.status,
        exc.code,
        HTTPStatus(exc.status).phrase,
        "La solicitud no se pudo completar.",
        headers={"Cache-Control": "no-store", **(exc.headers or {})},
    )


def problem_response(
    request: Request,
    status: int,
    code: str,
    title: str,
    detail: str,
    *,
    errors: list[dict[str, str]] | None = None,
    headers: Mapping[str, str] | None = None,
) -> JSONResponse:
    correlation = getattr(request.state, "request_id", None)
    if correlation is None:
        correlation = select_request_id(None)
        request.state.request_id = correlation
    content: dict[str, object] = {
        "type": f"https://lockus.mx/problems/{code}",
        "title": title,
        "status": status,
        "code": code,
        "detail": mask_text(detail),
        "request_id": correlation,
    }
    if errors is not None:
        content["errors"] = errors
    return JSONResponse(
        content, status_code=status, media_type="application/problem+json", headers=headers
    )


def http_error(request: Request, exc: Exception) -> JSONResponse:
    assert isinstance(exc, HTTPException)
    code = {404: "not_found", 405: "method_not_allowed"}.get(exc.status_code, "http_error")
    title = HTTPStatus(exc.status_code).phrase if exc.status_code in HTTPStatus else "HTTP error"
    return problem_response(request, exc.status_code, code, title, title, headers=exc.headers)


def validation_error(request: Request, exc: Exception) -> JSONResponse:
    assert isinstance(exc, RequestValidationError)
    # No se exponen input, ctx ni mensajes de validadores que puedan contener PII.
    errors = [
        {
            "field": mask_text(".".join(str(part) for part in item["loc"])),
            "message": "Valor invalido.",
        }
        for item in exc.errors()
    ]
    return problem_response(
        request,
        422,
        "validation_error",
        "Validation error",
        "La solicitud no es valida.",
        errors=errors,
    )


def internal_error(request: Request, _exc: Exception) -> JSONResponse:
    structlog.get_logger().error("request.failed")
    return problem_response(
        request, 500, "internal_error", "Internal server error", "Ocurrio un error interno."
    )
