"""Fabrica comun; rutas y comprobacion de salud sincronas."""

import sentry_sdk
import structlog
from alembic.config import Config
from alembic.migration import MigrationContext
from alembic.script import ScriptDirectory
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from starlette.exceptions import HTTPException
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.responses import JSONResponse, Response

from lockus.core.config import get_settings
from lockus.core.context import request_id, select_request_id
from lockus.core.errors import (
    account_error,
    http_error,
    integrity_error,
    internal_error,
    problem_response,
    validation_error,
)
from lockus.core.logging import configure_logging
from lockus.core.problems import Problem
from lockus.db.engine import get_engine
from lockus.db.partitions import missing_next_month
from lockus.security.telemetry import scrub_sentry_event

SERVICES = {
    "platform-api": "lockus.services.platform_api:app",
    "integration-ingress": "lockus.services.ingress:app",
    "event-worker": "lockus.services.event_worker:app",
    "messaging-worker": "lockus.services.messaging_worker:app",
}
_SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "same-origin",
    "Content-Security-Policy": (
        "default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; "
        "frame-ancestors 'none'"
    ),
}


class RequestMiddleware(BaseHTTPMiddleware):
    """Solo el adaptador ASGI es async; las rutas y psycopg usan el threadpool."""

    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        correlation = select_request_id(request.headers.get("X-Request-ID"))
        request.state.request_id = correlation
        token = request_id.set(correlation)
        context = structlog.contextvars.bind_contextvars(
            request_id=correlation, service=request.app.state.service
        )
        try:
            try:
                response = await call_next(request)
            except Exception as exc:
                if request.app.state.sentry_enabled:
                    sentry_sdk.capture_exception(exc)
                response = internal_error(request, exc)
            for name, value in _SECURITY_HEADERS.items():
                response.headers.setdefault(name, value)
            response.headers["X-Request-ID"] = correlation
            if request.app.state.cloud:
                response.headers["Strict-Transport-Security"] = (
                    "max-age=31536000; includeSubDomains"
                )
            structlog.get_logger().info("request.completed", status=response.status_code)
            return response
        finally:
            structlog.contextvars.reset_contextvars(**context)
            request_id.reset(token)


def create_app(service: str) -> FastAPI:
    if service not in SERVICES:
        raise ValueError(f"Servicio desconocido: {service}")
    settings = get_settings()
    configure_logging(service, settings.LOG_LEVEL)
    if settings.SENTRY_DSN.strip():
        sentry_sdk.init(
            dsn=settings.SENTRY_DSN,
            environment=settings.SENTRY_ENVIRONMENT,
            include_local_variables=False,
            max_request_body_size="never",
            before_send=scrub_sentry_event,
        )
    app = FastAPI(title=f"Lockus {service}", debug=False)
    app.state.service = service
    app.state.cloud = settings.ENVIRONMENT == "cloud"
    app.state.sentry_enabled = bool(settings.SENTRY_DSN.strip())
    app.add_middleware(RequestMiddleware)
    app.add_exception_handler(HTTPException, http_error)
    app.add_exception_handler(Problem, account_error)
    app.add_exception_handler(IntegrityError, integrity_error)
    app.add_exception_handler(RequestValidationError, validation_error)
    app.add_exception_handler(Exception, internal_error)
    migration_config = Config("alembic.ini")
    migration_heads = set(ScriptDirectory.from_config(migration_config).get_heads())

    @app.get("/health")
    @app.get("/healthz")
    def healthz() -> dict[str, str]:
        return {"status": "ok", "service": service}

    @app.get("/readyz")
    def readyz(request: Request) -> JSONResponse:
        if not (
            settings.DATABASE_URL.strip() or settings.CLOUDSQL_INSTANCE_CONNECTION_NAME.strip()
        ):
            return problem_response(
                request,
                503,
                "database_not_configured",
                "Service unavailable",
                "La base de datos no esta configurada.",
            )
        try:
            with get_engine().connect() as connection:
                connection.execute(text("SET LOCAL statement_timeout = 2000"))
                connection.execute(text("select 1"))
                current_heads = set(MigrationContext.configure(connection).get_current_heads())
                partitions_missing = missing_next_month(connection)
        except SQLAlchemyError:
            return problem_response(
                request,
                503,
                "database_unavailable",
                "Service unavailable",
                "La base de datos no esta disponible.",
            )
        if current_heads != migration_heads:
            return problem_response(
                request,
                503,
                "migrations_pending",
                "Service unavailable",
                "La base de datos tiene migraciones pendientes.",
            )
        if partitions_missing:
            return problem_response(
                request,
                503,
                "partition_missing",
                "Service unavailable",
                "Falta una particion futura.",
            )
        return JSONResponse({"status": "ok", "service": service})

    if service in ("event-worker", "messaging-worker"):
        from lockus.services.internal_queue import queue_router

        app.include_router(queue_router(service))
    return app
