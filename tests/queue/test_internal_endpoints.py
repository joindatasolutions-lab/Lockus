"""Rutas autenticadas, barridos extensibles y OIDC con firmas RSA sinteticas."""

import importlib
import shutil
import sys
import tempfile
import time
import uuid
from datetime import UTC, datetime, timedelta
from pathlib import Path
from unittest.mock import Mock

import httpx2
import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from google.auth import crypt, jwt
from sqlalchemy import Engine, select
from sqlalchemy.orm import Session

import lockus
from lockus.core.config import Settings
from lockus.db.models.queue import InboxEvent, OutboxEvent
from lockus.queue import inbox, internal_auth
from lockus.queue.inbox import HANDLERS
from lockus.queue.internal_auth import CERTS_URL, CertificateCache
from lockus.queue.pubsub import get_publisher
from lockus.queue.pubsub.fake import FakePublisher
from lockus.queue.sweeps import SWEEPS, load_all
from lockus.services.app_factory import create_app
from tests.support.client import make_client
from tests.support.factories import make_tenant


@pytest.mark.parametrize(
    "service,model,fields,name",
    [
        ("event-worker", InboxEvent, {"source": "replay"}, "requeue-stale-inbox"),
        ("messaging-worker", OutboxEvent, {"kind": "notify_admin"}, "requeue-stale-outbox"),
    ],
)
async def test_internal_auth_sweep_and_push(
    queue_engine: Engine, monkeypatch, service, model, fields, name
):
    # Esta prueba cubre filas sin manejador (quedan 'ignored'); 'replay' ya tiene uno en produccion.
    monkeypatch.delitem(HANDLERS, "replay", raising=False)
    with Session(queue_engine) as session:
        tenant = make_tenant(session)
        for key, locked_until in [
            ("expired", datetime.now(UTC) - timedelta(minutes=1)),
            ("active", datetime.now(UTC) + timedelta(hours=1)),
        ]:
            inbox.enqueue(
                session,
                model,
                tenant_id=tenant.id,
                dedupe_key=key,
                payload={},
                status="processing",
                locked_until=locked_until,
                **fields,
            )
        session.commit()
    async with make_client(create_app(service)) as client:
        for headers in [{}, {"X-Internal-Token": "wrong"}, {"X-Internal-Token": ""}]:
            response = await client.post(f"/internal/sweeps/{name}", headers=headers)
            assert response.status_code == 401
            assert response.json()["code"] == "unauthorized"
            assert response.headers["content-type"] == "application/problem+json"
            response = await client.post(
                "/internal/pubsub/push", json={"message": {}}, headers=headers
            )
            assert response.status_code == 401
        headers = {"X-Internal-Token": "test-internal-token"}
        response = await client.post(f"/internal/sweeps/{name}", headers=headers)
        assert response.status_code == 200 and response.json() == {"requeued": 1}
        response = await client.post(f"/internal/sweeps/{name}", headers=headers)
        assert response.json() == {"requeued": 0}
        for unknown in [
            "unknown",
            "requeue-stale-outbox" if model is InboxEvent else "requeue-stale-inbox",
        ]:
            assert (
                await client.post(f"/internal/sweeps/{unknown}", headers=headers)
            ).status_code == 404
        response = await client.post(
            "/internal/pubsub/push", json={"message": {"data": "e30="}}, headers=headers
        )
        assert response.status_code == 204 and response.content == b""
        assert (
            await client.post("/internal/pubsub/push", json={}, headers=headers)
        ).status_code == 422
    with Session(queue_engine) as session:
        states = dict(session.execute(select(model.dedupe_key, model.status)).all())
        assert states == {"expired": "ignored", "active": "processing"}


@pytest.mark.parametrize(
    "service,model,fields,final",
    [
        ("event-worker", InboxEvent, {"source": "meta"}, "processed"),
        ("messaging-worker", OutboxEvent, {"kind": "notify_admin"}, "done"),
    ],
)
async def test_handlers_without_open_session_and_failures_retry(
    queue_engine: Engine, monkeypatch: pytest.MonkeyPatch, service, model, fields, final
):
    def handler(row):
        assert queue_engine.pool.checkedout() == 0
        if row.dedupe_key == "failure":
            raise RuntimeError("synthetic-secret +5215512345678")

    monkeypatch.setattr(inbox, "HANDLERS", {next(iter(fields.values())): handler})
    with Session(queue_engine) as session:
        tenant = make_tenant(session)
        for key in ["success", "failure"]:
            inbox.enqueue(session, model, tenant_id=tenant.id, dedupe_key=key, payload={}, **fields)
        session.commit()
    async with make_client(create_app(service)) as client:
        response = await client.post(
            "/internal/pubsub/push",
            json={"message": {}},
            headers={"X-Internal-Token": "test-internal-token"},
        )
    assert response.status_code == 204
    with Session(queue_engine) as session:
        rows = {row.dedupe_key: row for row in session.scalars(select(model))}
        assert rows["success"].status == final
        assert rows["failure"].status == "pending"
        assert rows["failure"].last_error == "handler_failed"


def test_load_all_discovers_new_package_sweep(monkeypatch: pytest.MonkeyPatch):
    # Hereda permisos del temporal directamente; pytest tmp_path falla en este sandbox.
    tmp_path = Path(tempfile.gettempdir()) / f"lockus-sweeps-{uuid.uuid7()}"
    package = tmp_path / "synthetic_sweeps"
    package.mkdir(parents=True)
    (package / "__init__.py").write_text("", encoding="utf8")
    (package / "sweeps.py").write_text(
        "from lockus.queue.sweeps import sweep\n"
        '@sweep("synthetic-future")\n'
        'def future():\n    return {"requeued": 7}\n',
        encoding="utf8",
    )
    monkeypatch.setattr(lockus, "__path__", [*lockus.__path__, str(tmp_path)])
    importlib.invalidate_caches()
    try:
        load_all()
        load_all()
        assert SWEEPS["synthetic-future"]() == {"requeued": 7}
    finally:
        SWEEPS.pop("synthetic-future", None)
        sys.modules.pop("lockus.synthetic_sweeps.sweeps", None)
        sys.modules.pop("lockus.synthetic_sweeps", None)
        shutil.rmtree(tmp_path)


@pytest.fixture(scope="module")
def signing_key():
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    private = key.private_bytes(
        serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()
    )
    public = key.public_key().public_bytes(
        serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo
    )
    return crypt.RSASigner.from_string(private, key_id="synthetic-key"), public.decode()


@pytest.mark.parametrize(
    "invalid",
    [
        None,
        "aud",
        "email",
        "iss",
        "exp",
        "iat",
        "email_verified",
        "signature",
        "algorithm",
        "malformed",
        "certs",
    ],
)
async def test_oidc_signature_identity_expiry_and_cached_certificates(
    monkeypatch: pytest.MonkeyPatch, signing_key, invalid
):
    signer, public = signing_key
    calls = []

    class FakeTransport(httpx2.BaseTransport):
        def handle_request(self, request):
            calls.append(str(request.url))
            if invalid == "certs":
                return httpx2.Response(503)
            return httpx2.Response(
                200,
                json={"synthetic-key": public},
                headers={"cache-control": "public, max-age=3600"},
            )

    cache = CertificateCache(FakeTransport())
    monkeypatch.setattr(internal_auth, "get_certificate_cache", lambda: cache)
    config = Settings(
        _env_file=None,
        INTERNAL_AUTH_MODE="oidc",
        INTERNAL_OIDC_AUDIENCE="https://worker.invalid",
        INTERNAL_OIDC_SERVICE_ACCOUNT="worker@example.invalid",
    )
    monkeypatch.setattr(internal_auth, "get_settings", lambda: config)
    claims = dict(
        iss="https://accounts.google.com",
        aud=config.INTERNAL_OIDC_AUDIENCE,
        email=config.INTERNAL_OIDC_SERVICE_ACCOUNT,
        email_verified=True,
        sub="synthetic-subject",
        iat=int(time.time()) - 1,
        exp=int(time.time()) + 600,
    )
    if invalid in ["aud", "email", "iss"]:
        claims[invalid] = "wrong"
    elif invalid == "exp":
        claims["exp"] = int(time.time()) - 60
    elif invalid == "iat":
        claims["iat"] = int(time.time()) + 120
    elif invalid == "email_verified":
        claims["email_verified"] = False
    token = jwt.encode(signer, claims).decode()
    if invalid == "signature":
        start, payload, signature = token.split(".")
        token = ".".join([start, payload, ("A" if signature[0] != "A" else "B") + signature[1:]])
    elif invalid == "algorithm":
        token = jwt.encode(signer, claims, header={"alg": "HS256"}).decode()
    elif invalid == "malformed":
        token = "bad.token"
    async with make_client(create_app("event-worker")) as client:
        for _ in range(2):
            response = await client.post(
                "/internal/sweeps/unknown", headers={"Authorization": f"Bearer {token}"}
            )
            assert response.status_code == (404 if invalid is None else 401)
        assert (await client.post("/internal/sweeps/unknown")).status_code == 401
        assert (
            await client.post(
                "/internal/sweeps/unknown", headers={"X-Internal-Token": "test-internal-token"}
            )
        ).status_code == 401
    assert all(url == CERTS_URL for url in calls)
    assert len(calls) == (
        0 if invalid in ["algorithm", "malformed"] else 2 if invalid == "certs" else 1
    )


def test_fake_factory_never_creates_gcp_client(monkeypatch: pytest.MonkeyPatch):
    get_publisher.cache_clear()
    try:
        assert isinstance(get_publisher(), FakePublisher)
        assert get_publisher() is get_publisher()
    finally:
        get_publisher.cache_clear()


def test_gcp_adapter_factory_paths_payload_and_attributes(monkeypatch: pytest.MonkeyPatch):
    from lockus.queue import pubsub
    from lockus.queue.pubsub import gcp

    sdk = Mock()
    sdk.topic_path.return_value = "projects/synthetic/topics/wakeup"
    sdk.publish.return_value.result.return_value = "synthetic-message-id"
    constructor = Mock(return_value=sdk)
    monkeypatch.setattr(gcp.pubsub_v1, "PublisherClient", constructor)
    settings = Settings(_env_file=None, PUBSUB_MODE="gcp", GCP_PROJECT_ID="synthetic")
    monkeypatch.setattr(pubsub, "get_settings", lambda: settings)
    get_publisher.cache_clear()
    try:
        publisher = get_publisher()
        assert isinstance(publisher, gcp.GcpPublisher)
        assert publisher.publish("wakeup", b"{}", {"kind": "inbox"}) == "synthetic-message-id"
        sdk.topic_path.assert_called_once_with("synthetic", "wakeup")
        sdk.publish.assert_called_once_with("projects/synthetic/topics/wakeup", b"{}", kind="inbox")
        sdk.publish.return_value.result.assert_called_once_with(timeout=30)
        publisher.publish("projects/synthetic/topics/full", b"payload", {})
        assert sdk.topic_path.call_count == 1
        assert sdk.publish.call_args.args[0] == "projects/synthetic/topics/full"
        constructor.assert_called_once_with()
    finally:
        get_publisher.cache_clear()
