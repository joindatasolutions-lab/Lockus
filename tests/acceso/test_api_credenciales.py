"""Permisos, errores estables, auditoria, enlace de acceso y estado enmascarado."""

from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import select

from lockus.core.config import get_settings
from lockus.core.logging import mask_phone
from lockus.db.models.core import AuditLog
from lockus.db.models.customers import ConsentRecord, Contact
from lockus.db.models.whatsapp_access import WhatsAppSession
from lockus.domain.whatsapp_access import credentials
from tests.support.client import csrf_headers, login_as
from tests.support.factories import make_tenant, make_user

pytestmark = pytest.mark.db


def access_path(contact):
    return f"/api/v1/contacts/{contact.id}/whatsapp-access"


async def test_generate_reveal_each_time_audited_and_no_plaintext_logs(
    db, client, access_world, monkeypatch, capsys, caplog
):
    w = access_world
    monkeypatch.setattr(get_settings(), "WHATSAPP_PUBLIC_NUMBER", "+5215500000000")
    await login_as(client, w.actor)
    path = access_path(w.contact)
    empty = await client.get(path)
    assert empty.status_code == 200
    assert empty.json()["credential_status"] == "missing"
    assert empty.json()["session"] is None
    assert empty.json()["suggested_username"] == "ana.maria.lopez"
    generated = await client.post(
        path + "/credential", headers=csrf_headers(client), json={"username": "ana.lopez"}
    )
    assert generated.status_code == 201
    assert "password" not in generated.json()
    for _ in range(2):
        response = await client.get(path + "/password")
        assert response.status_code == 200
        assert response.headers["Cache-Control"] == "no-store"
        value = response.json()
        password = value["password"]
        assert len(password) == 10
        assert value["username"] == "ana.lopez"
        assert value["access_text"] == f"ACCESO ana.lopez {password}"
        assert value["whatsapp_url"] == (
            f"https://wa.me/5215500000000?text=ACCESO%20ana.lopez%20{password}"
        )
    state = (await client.get(path)).json()
    assert state["credential_status"] == "valid"
    assert password not in str(state)
    rows = db.scalars(select(AuditLog).where(AuditLog.action.like("acceso_whatsapp.%"))).all()
    assert [row.action for row in rows].count("acceso_whatsapp.clave_generada") == 1
    assert [row.action for row in rows].count("acceso_whatsapp.clave_vista") == 2
    assert all(
        row.entity_id == str(w.contact.id)
        and row.actor_user_id == w.actor.id
        and row.tenant_id == w.tenant.id
        for row in rows
    )
    assert all(password not in str(row.detail) for row in rows)
    captured = capsys.readouterr()
    assert password not in captured.out + captured.err + caplog.text


@pytest.mark.parametrize("role", ["viewer", "operator"])
async def test_all_access_routes_deny_non_managers(db, client, access_world, role):
    w = access_world
    actor = make_user(db, w.tenant, role=role)
    await login_as(client, actor)
    path = access_path(w.contact)
    for method, suffix in [
        ("GET", ""),
        ("GET", "/password"),
        ("POST", "/credential"),
        ("DELETE", "/credential"),
        ("DELETE", "/session"),
    ]:
        response = await client.request(
            method,
            path + suffix,
            headers=csrf_headers(client),
            json={"username": "ana"} if method == "POST" else None,
        )
        assert response.status_code == 403
        assert response.json()["code"] == "forbidden"
        assert response.headers["content-type"] == "application/problem+json"


async def test_foreign_contact_is_404_for_every_operation(db, client, access_world):
    w = access_world
    other = make_tenant(db)
    foreign = Contact(tenant_id=other.id, full_name="Foreign", phone_e164="+5215511112222")
    db.add(foreign)
    db.commit()
    await login_as(client, w.actor)
    path = access_path(foreign)
    for method, suffix in [
        ("GET", ""),
        ("GET", "/password"),
        ("POST", "/credential"),
        ("DELETE", "/credential"),
        ("DELETE", "/session"),
    ]:
        response = await client.request(
            method,
            path + suffix,
            headers=csrf_headers(client),
            json={"username": "ana"} if method == "POST" else None,
        )
        assert response.status_code == 404
        assert response.json()["code"] == "not_found"
        assert response.headers["content-type"] == "application/problem+json"


@pytest.mark.parametrize("consent", [None, "opt_out"])
async def test_generate_requires_latest_opt_in(db, client, access_world, consent):
    w = access_world
    target = w.contact
    if consent is None:
        target = Contact(tenant_id=w.tenant.id, full_name="No consent", phone_e164="+5215511113333")
        db.add(target)
    else:
        db.add(
            ConsentRecord(
                tenant_id=w.tenant.id,
                contact_id=target.id,
                decision=consent,
                source="admin_import",
                occurred_at=datetime.now(UTC),
            )
        )
    db.commit()
    await login_as(client, w.actor)
    response = await client.post(
        access_path(target) + "/credential", headers=csrf_headers(client), json={"username": "ana"}
    )
    assert response.status_code == 409
    assert response.json()["code"] == "consent_required"
    assert response.headers["content-type"] == "application/problem+json"
    assert not db.scalar(
        select(AuditLog).where(AuditLog.action == "acceso_whatsapp.clave_generada")
    )


async def test_username_conflict_is_stable_409(db, client, access_world):
    w = access_world
    other = Contact(tenant_id=w.tenant.id, full_name="Other", phone_e164="+5215511113333")
    db.add(other)
    db.flush()
    db.add(
        ConsentRecord(
            tenant_id=w.tenant.id,
            contact_id=other.id,
            decision="opt_in",
            source="admin_import",
            occurred_at=datetime.now(UTC),
        )
    )
    credentials.generate(db, w.context, w.actor, w.contact.id, "taken")
    db.commit()
    await login_as(client, w.actor)
    response = await client.post(
        access_path(other) + "/credential", headers=csrf_headers(client), json={"username": "taken"}
    )
    assert response.status_code == 409 and response.json()["code"] == "usuario_en_uso"
    assert response.headers["content-type"] == "application/problem+json"


@pytest.mark.parametrize("username", ["AAa", "ab", "x" * 31, "ana lopez", "áaa", "ana\n"])
async def test_invalid_username_is_422(client, access_world, username):
    await login_as(client, access_world.actor)
    response = await client.post(
        access_path(access_world.contact) + "/credential",
        headers=csrf_headers(client),
        json={"username": username},
    )
    assert response.status_code == 422 and response.json()["code"] == "validation_error"


@pytest.mark.parametrize("invalid", ["expired", "revoked", "missing"])
async def test_expired_revoked_or_missing_cannot_be_revealed(db, client, access_world, invalid):
    w = access_world
    if invalid != "missing":
        credentials.generate(db, w.context, w.actor, w.contact.id, "ana")
        row = credentials.current_credential(db, w.context, w.contact.id)
        if invalid == "expired":
            row.created_at = datetime.now(UTC) - timedelta(days=31)
            row.expires_at = datetime.now(UTC) - timedelta(days=1)
        else:
            credentials.revoke(db, w.context, w.actor, w.contact.id)
        db.commit()
    await login_as(client, w.actor)
    path = access_path(w.contact)
    response = await client.get(path + "/password")
    assert response.status_code == 404 and response.json()["code"] == "password_not_available"
    assert (await client.get(path)).json()["credential_status"] == "missing"
    assert not db.scalar(select(AuditLog).where(AuditLog.action == "acceso_whatsapp.clave_vista"))


async def test_revoke_and_close_session_status_masks_actual_sender(db, client, access_world):
    w = access_world
    credentials.generate(db, w.context, w.actor, w.contact.id, "ana")
    sender = "+5215500009876"
    at = datetime.now(UTC)
    session = WhatsAppSession(
        tenant_id=w.tenant.id,
        contact_id=w.contact.id,
        phone_e164=sender,
        started_at=at,
        expires_at=at + timedelta(hours=24),
    )
    db.add(session)
    db.commit()
    await login_as(client, w.actor)
    path = access_path(w.contact)
    status = (await client.get(path)).json()
    assert status["session"]["masked_phone"] == mask_phone(sender)
    assert sender not in str(status) and w.contact.phone_e164 not in str(status)
    assert status["session"]["started_at"] == at.isoformat()
    assert (
        await client.delete(path + "/credential", headers=csrf_headers(client))
    ).status_code == 204
    assert (await client.get(path + "/password")).status_code == 404
    assert (await client.delete(path + "/session", headers=csrf_headers(client))).status_code == 204
    db.refresh(session)
    assert session.revoked_at is not None and session.revoked_by == w.actor.id
    assert (await client.get(path)).json()["session"] is None


async def test_super_admin_needs_live_grant(db, client, access_world):
    w = access_world
    actor = make_user(db, role="super_admin")
    await login_as(client, actor)
    path = access_path(w.contact)
    assert (await client.get(path)).json()["code"] == "break_glass_required"
    headers = {**csrf_headers(client), "X-Tenant-Id": str(w.tenant.id)}
    assert (await client.get(path, headers=headers)).status_code == 403
    grant = await client.post(
        "/api/v1/break-glass",
        headers=csrf_headers(client),
        json={"tenant_id": str(w.tenant.id), "reason": "Synthetic grant reason", "minutes": 30},
    )
    assert grant.status_code == 201
    generated = await client.post(path + "/credential", headers=headers, json={"username": "ana"})
    assert generated.status_code == 201
    assert (await client.get(path + "/password", headers=headers)).status_code == 200
    assert (await client.get(path, headers=headers)).status_code == 200
