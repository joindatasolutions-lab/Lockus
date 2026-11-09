"""Contratos E1-T2 sin secretos, base real ni red externa."""

import asyncio
import json
from collections.abc import AsyncIterator, Iterator
from unittest.mock import MagicMock, Mock
from uuid import UUID, uuid4

import httpx2
import pytest
import structlog
from cryptography.fernet import Fernet
from fastapi import FastAPI, HTTPException
from pydantic import ValidationError
from sqlalchemy.exc import OperationalError

from lockus import cli
from lockus.commands import serve, smoke
from lockus.core.config import Settings, child_env, get_settings
from lockus.core.logging import configure_logging, mask_phone
from lockus.services import app_factory
from lockus.services.app_factory import SERVICES, create_app


@pytest.fixture(autouse=True)
def isolated_settings(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    for name in Settings.model_fields:
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("ENVIRONMENT", "test")
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


@pytest.fixture
def app() -> FastAPI:
    return create_app("platform-api")


@pytest.fixture
async def client(app: FastAPI) -> AsyncIterator[httpx2.AsyncClient]:
    async with httpx2.AsyncClient(
        transport=httpx2.ASGITransport(app=app), base_url="https://test"
    ) as instance:
        yield instance


@pytest.mark.parametrize("service", SERVICES)
async def test_health_and_security(service: str) -> None:
    async with httpx2.AsyncClient(
        transport=httpx2.ASGITransport(app=create_app(service)), base_url="https://test"
    ) as client:
        response = await client.get("/healthz")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "service": service}
    assert UUID(response.headers["X-Request-ID"])
    assert response.headers["X-Content-Type-Options"] == "nosniff"
    assert response.headers["Referrer-Policy"] == "same-origin"
    assert response.headers["Content-Security-Policy"] == (
        "default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; "
        "frame-ancestors 'none'"
    )
    assert "Strict-Transport-Security" not in response.headers


async def test_ready_without_database(client: httpx2.AsyncClient) -> None:
    response = await client.get("/readyz")
    assert response.status_code == 503
    assert response.headers["content-type"] == "application/problem+json"
    assert response.json()["code"] == "database_not_configured"


@pytest.mark.parametrize("unavailable", [False, True])
async def test_ready_database(monkeypatch: pytest.MonkeyPatch, unavailable: bool) -> None:
    url = "postgresql+psycopg://fake:synthetic@127.0.0.1:1/lockus_test"
    monkeypatch.setenv("DATABASE_URL", url)
    engine = MagicMock()
    if unavailable:
        engine.connect.side_effect = OperationalError("select 1", {}, Exception("synthetic secret"))
    monkeypatch.setattr(app_factory, "get_engine", lambda: engine)
    monkeypatch.setattr(app_factory.ScriptDirectory, "get_heads", lambda self: ["synthetic_head"])
    migration_context = Mock(get_current_heads=Mock(return_value=["synthetic_head"]))
    monkeypatch.setattr(
        app_factory.MigrationContext, "configure", Mock(return_value=migration_context)
    )
    async with httpx2.AsyncClient(
        transport=httpx2.ASGITransport(app=create_app("platform-api")), base_url="https://test"
    ) as client:
        response = await client.get("/readyz")
    engine.connect.assert_called_once_with()
    assert response.status_code == (503 if unavailable else 200)
    if unavailable:
        assert response.json()["code"] == "database_unavailable"
        assert "synthetic secret" not in response.text
    else:
        connection = engine.connect.return_value.__enter__.return_value
        expected_sql = ["SET LOCAL statement_timeout = 2000", "select 1"]
        assert [str(call.args[0]) for call in connection.execute.call_args_list] == expected_sql
        migration_context.get_current_heads.assert_called_once_with()


@pytest.mark.parametrize(
    "method,path,status,code",
    [
        ("GET", "/api/v1/ruta-inexistente", 404, "not_found"),
        ("POST", "/healthz", 405, "method_not_allowed"),
        ("GET", "/explode", 500, "internal_error"),
        ("GET", "/quantity?value=tel%2B5215512345678", 422, "validation_error"),
        ("GET", "/denied", 403, "http_error"),
    ],
)
async def test_problems(
    app: FastAPI,
    client: httpx2.AsyncClient,
    method: str,
    path: str,
    status: int,
    code: str,
) -> None:
    @app.get("/explode")
    def explode() -> None:
        raise RuntimeError("synthetic-secret +5215512345678")

    @app.get("/quantity")
    def quantity(value: int) -> int:
        return value

    @app.get("/denied")
    def denied() -> None:
        raise HTTPException(403, detail="synthetic-secret +5215512345678")

    correlation = str(uuid4())
    response = await client.request(method, path, headers={"X-Request-ID": correlation})
    assert response.status_code == status
    assert response.headers["content-type"] == "application/problem+json"
    problem = response.json()
    assert problem["code"] == code
    assert problem["status"] == status
    assert problem["request_id"] == response.headers["X-Request-ID"] == correlation
    assert problem["type"] == f"https://lockus.mx/problems/{code}"
    assert problem["title"] and problem["detail"]
    assert response.headers["X-Content-Type-Options"] == "nosniff"
    assert "frame-ancestors 'none'" in response.headers["Content-Security-Policy"]
    assert all(
        text not in response.text
        for text in ("Traceback", "RuntimeError", "synthetic-secret", "+5215512345678")
    )
    if status == 422:
        assert problem["errors"] == [{"field": "query.value", "message": "Valor invalido."}]
    if status == 405:
        assert "GET" in response.headers["Allow"]


async def test_request_context(
    client: httpx2.AsyncClient, capsys: pytest.CaptureFixture[str]
) -> None:
    identifiers = [str(uuid4()) for _ in range(4)]
    responses = await asyncio.gather(
        *(client.get("/healthz", headers={"X-Request-ID": value}) for value in identifiers)
    )
    assert [response.headers["X-Request-ID"] for response in responses] == identifiers
    logs = [json.loads(line) for line in capsys.readouterr().out.splitlines()]
    assert {item["request_id"] for item in logs} == set(identifiers)
    assert all(item["service"] == "platform-api" for item in logs)
    response = await client.get("/healthz", headers={"X-Request-ID": "invalid"})
    assert UUID(response.headers["X-Request-ID"])


@pytest.mark.parametrize("dsn", ["", "https://synthetic@example.invalid/1"])
async def test_sentry_and_cloud_headers(monkeypatch: pytest.MonkeyPatch, dsn: str) -> None:
    settings = Settings(
        _env_file=None,
        ENVIRONMENT="cloud",
        PASSWORD_ENCRYPTION_KEY=Fernet.generate_key().decode(),
        COOKIE_SECURE=True,
        INTERNAL_AUTH_MODE="oidc",
        SENTRY_DSN=dsn,
        SENTRY_ENVIRONMENT="cloud",
    )
    monkeypatch.setattr(app_factory, "get_settings", lambda: settings)
    initialize = Mock()
    monkeypatch.setattr(app_factory.sentry_sdk, "init", initialize)
    async with httpx2.AsyncClient(
        transport=httpx2.ASGITransport(app=create_app("platform-api")), base_url="https://test"
    ) as client:
        response = await client.get("/api/v1/ruta-inexistente")
    assert response.headers["Strict-Transport-Security"] == "max-age=31536000; includeSubDomains"
    if dsn:
        initialize.assert_called_once_with(
            dsn=dsn,
            environment="cloud",
            include_local_variables=False,
            max_request_body_size="never",
            before_send=app_factory.scrub_sentry_event,
        )
    else:
        initialize.assert_not_called()


def test_defaults_cache_and_child_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("ENVIRONMENT")
    local = Settings(_env_file=None)
    assert local.ENVIRONMENT == "local" and local.DATABASE_URL == ""
    assert (local.WHATSAPP_PROVIDER, local.AI_PROVIDER, local.WIALON_MODE) == ("fake",) * 3
    monkeypatch.setenv("ENVIRONMENT", "test")
    monkeypatch.setenv("LOCKUS_TEST_PARENT", "parent")
    assert get_settings() is get_settings()
    assert child_env({"LOCKUS_TEST_PARENT": "child"})["LOCKUS_TEST_PARENT"] == "child"
    assert child_env({})["LOCKUS_TEST_PARENT"] == "parent"


@pytest.mark.parametrize(
    "name,provider,required",
    [
        (
            "WHATSAPP_PROVIDER",
            "meta",
            "META_PHONE_NUMBER_ID META_ACCESS_TOKEN META_APP_SECRET META_WEBHOOK_VERIFY_TOKEN",
        ),
        ("WIALON_MODE", "live", "WIALON_BASE_URL"),
        ("AI_PROVIDER", "openai", "OPENAI_API_KEY OPENAI_MODEL"),
    ],
)
def test_cloud_provider_requirements(name: str, provider: str, required: str) -> None:
    fields = required.split()
    values = {name: provider}
    with pytest.raises(ValidationError) as error:
        Settings(_env_file=None, ENVIRONMENT="cloud", **values)
    assert all(
        name in str(error.value) for name in ["COOKIE_SECURE", "INTERNAL_AUTH_MODE", *fields]
    )
    Settings(_env_file=None, ENVIRONMENT="local", **values)
    Settings(
        _env_file=None,
        ENVIRONMENT="cloud",
        COOKIE_SECURE=True,
        PASSWORD_ENCRYPTION_KEY=Fernet.generate_key().decode(),
        INTERNAL_AUTH_MODE="oidc",
        **values,
        **dict.fromkeys(fields, "synthetic"),
    )


def test_masking_and_json_logging(capsys: pytest.CaptureFixture[str]) -> None:
    assert mask_phone("+5215512345678") == "+52xxxxxxx5678"
    configure_logging("event-worker")
    keys = ["token", "secret", "password", "authorization", "api_key", "META_ACCESS_TOKEN"]
    secrets = dict.fromkeys(keys, "synthetic-secret")
    structlog.get_logger().info(
        "call +5215512345678",
        phone="+5215512345678",
        **secrets,
        nested=[{**secrets, "contact": "tel +5215512345678"}],
    )
    output = capsys.readouterr().out
    event = json.loads(output)
    assert "+5215512345678" not in output and "synthetic-secret" not in output
    assert event["phone"] == "+52xxxxxxx5678" and event["level"] == "info"
    assert event["service"] == "event-worker" and event["timestamp"].endswith("Z")
    assert "request_id" in event
    assert all(event[key] == "[REDACTED]" for key in secrets)
    assert all(event["nested"][0][key] == "[REDACTED]" for key in secrets)


@pytest.mark.parametrize("explicit", [False, True])
def test_serve_cli(monkeypatch: pytest.MonkeyPatch, explicit: bool) -> None:
    monkeypatch.setenv("LOCKUS_SERVICE", "event-worker")
    monkeypatch.setenv("PORT", "8765")
    launch = Mock()
    monkeypatch.setattr(serve.uvicorn, "run", launch)
    argv = ["serve", "--service", "messaging-worker", "--port", "8766", "--host", "0.0.0.0"]
    assert cli.main(argv if explicit else ["serve"]) == 0
    launch.assert_called_once_with(
        SERVICES["messaging-worker" if explicit else "event-worker"],
        host="0.0.0.0" if explicit else "127.0.0.1",
        port=8766 if explicit else 8765,
        access_log=False,
    )


@pytest.mark.parametrize("healthy", [False, True])
def test_smoke_cleanup(monkeypatch: pytest.MonkeyPatch, healthy: bool) -> None:
    class FakeTransport(httpx2.BaseTransport):
        def handle_request(self, request: httpx2.Request) -> httpx2.Response:
            assert request.url.path == "/healthz"
            service = "platform-api" if healthy else "wrong-service"
            return httpx2.Response(200, json={"status": "ok", "service": service})

    original_client = httpx2.Client
    monkeypatch.setattr(
        smoke.httpx2, "Client", lambda **kw: original_client(transport=FakeTransport(), **kw)
    )
    process = Mock()
    process.poll.return_value = None
    monkeypatch.setattr(smoke.shutil, "which", lambda name: "synthetic-lockus")
    launch = Mock(return_value=process)
    monkeypatch.setattr(smoke.subprocess, "Popen", launch)
    argv = ["smoke", "--service", "platform-api", "--get", "healthz", "--expect", "platform-api"]
    assert cli.main(argv) == (0 if healthy else 1)
    command = launch.call_args.args[0]
    assert command[0] == "synthetic-lockus"
    assert command[1:4] == ["serve", "--service", "platform-api"]
    process.terminate.assert_called_once()
    process.wait.assert_called_once_with(timeout=5)
