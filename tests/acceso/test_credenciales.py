"""Hash/cifrado, rotacion atomica, vigencia, aislamiento y bloqueo por credencial."""

import re
from datetime import UTC, datetime, timedelta
from unittest.mock import Mock
from uuid import uuid7

import pytest
from pydantic import ValidationError
from sqlalchemy import select, text
from sqlalchemy.exc import IntegrityError

from lockus.core.config import Settings, get_settings
from lockus.core.problems import Problem
from lockus.db.models.customers import ConsentRecord, Contact
from lockus.db.models.whatsapp_access import WhatsAppCredential, WhatsAppSession
from lockus.domain.whatsapp_access import credentials, verification
from lockus.security.password_vault import decrypt_password, encrypt_password
from lockus.security.passwords import hash_password, verify_password
from lockus.security.rbac import TenantContext
from tests.support.factories import make_tenant


@pytest.mark.parametrize("name", ["Ana Maria Lopez", "Álvaro Ñúñez", "李", "a", "X" * 100])
def test_suggestion_and_password_alphabet(name):
    assert re.fullmatch(r"[a-z0-9._-]{3,30}", credentials.suggest_username(name))
    passwords = {credentials.generate_password() for _ in range(20)}
    assert len(passwords) == 20
    assert all(len(p) == 10 and not set(p) & set("0O1lI") for p in passwords)
    assert credentials.suggest_username("Álvaro Ñúñez") == "alvaro.nunez"


def test_argon2id_and_fernet_are_independent():
    password = credentials.generate_password()
    encoded = hash_password(password)
    encrypted = encrypt_password(password)
    assert encoded.startswith("$argon2id$")
    assert password not in encoded and password not in encrypted
    assert decrypt_password(encrypted) == password
    assert verify_password(encoded, password)
    assert not verify_password(encoded, "wrong-password")
    with pytest.raises(Problem, match="password_not_available"):
        decrypt_password("tampered")


def test_unknown_user_uses_dummy_hash_and_constant_time_comparison(monkeypatch):
    db = Mock()
    db.scalar.return_value = None
    verify = Mock(wraps=verify_password)
    compare = Mock(wraps=verification.hmac.compare_digest)
    monkeypatch.setattr(verification, "verify_password", verify)
    monkeypatch.setattr(verification.hmac, "compare_digest", compare)
    context = TenantContext(uuid7())
    assert verification.verify_credential(db, context, "unknown", "wrong-password") is None
    verify.assert_called_once_with(None, "wrong-password")
    compare.assert_called_once()
    db.flush.assert_not_called()


@pytest.mark.parametrize("number", ["5215512345678", "+012345678", "+123", "+" + "2" * 16])
def test_public_number_must_be_e164(number):
    with pytest.raises(ValidationError):
        Settings(_env_file=None, WHATSAPP_PUBLIC_NUMBER=number)


def test_access_settings_defaults():
    settings = Settings(_env_file=None)
    assert settings.WHATSAPP_SESSION_HOURS == 24
    assert settings.WHATSAPP_KEY_VALID_DAYS == 30
    assert settings.WHATSAPP_ACCESS_MAX_ATTEMPTS == 5
    assert settings.WHATSAPP_ACCESS_WINDOW_MINUTES == 15
    assert settings.WHATSAPP_ACCESS_PROMPTS_PER_DAY == 10
    assert settings.WHATSAPP_PUBLIC_NUMBER == ""


def test_credential_lock_window_without_database(monkeypatch):
    at = datetime.now(UTC)
    context = TenantContext(uuid7())
    password = credentials.generate_password()
    row = WhatsAppCredential(
        tenant_id=context.tenant_id,
        contact_id=uuid7(),
        username="ana",
        password_hash=hash_password(password),
        failures=0,
        locked_until=None,
        expires_at=at + timedelta(days=1),
    )
    contact = Contact(id=row.contact_id, tenant_id=context.tenant_id, status="active")
    db = Mock()
    db.scalar.return_value = row
    monkeypatch.setattr(verification, "find", lambda *_: contact)
    monkeypatch.setattr(verification, "has_consent", lambda *_, **__: True)
    for _ in range(10):
        assert verification.verify_credential(db, context, "ana", "wrong", now=at) is None
    assert row.failures == 10 and row.locked_until == at + timedelta(minutes=30)
    assert verification.verify_credential(db, context, "ana", password, now=at) is None
    assert row.failures == 10
    assert (
        verification.verify_credential(db, context, "ana", password, now=at + timedelta(minutes=30))
        is contact
    )
    assert row.failures == 0 and row.locked_until is None
    assert row.last_used_at == at + timedelta(minutes=30)


@pytest.mark.db
def test_rotation_revokes_old_and_keeps_only_hash_and_ciphertext(db, access_world, monkeypatch):
    w = access_world
    monkeypatch.setattr(get_settings(), "WHATSAPP_KEY_VALID_DAYS", 7)
    credentials.generate(db, w.context, w.actor, w.contact.id, "ana.lopez")
    old = credentials.current_credential(db, w.context, w.contact.id)
    password = credentials.reveal(db, w.context, w.actor, w.contact.id).password
    assert old.password_hash.startswith("$argon2id$")
    assert old.password_encrypted != password
    assert verify_password(old.password_hash, password)
    assert old.expires_at - old.created_at == timedelta(days=7)
    credentials.generate(db, w.context, w.actor, w.contact.id, "ana.lopez")
    db.flush()
    assert old.revoked_at is not None
    current = credentials.current_credential(db, w.context, w.contact.id)
    assert current.id != old.id
    assert not verify_password(current.password_hash, password)
    credentials.revoke(db, w.context, w.actor, w.contact.id)
    with pytest.raises(Problem, match="password_not_available"):
        credentials.reveal(db, w.context, w.actor, w.contact.id)


@pytest.mark.db
def test_username_conflict_preserves_previous_credential_and_is_tenant_scoped(db, access_world):
    w = access_world
    second = Contact(tenant_id=w.tenant.id, full_name="Other", phone_e164="+5215512345679")
    db.add(second)
    db.flush()
    db.add(
        ConsentRecord(
            tenant_id=w.tenant.id,
            contact_id=second.id,
            decision="opt_in",
            source="admin_import",
            occurred_at=datetime.now(UTC),
        )
    )
    db.flush()
    credentials.generate(db, w.context, w.actor, w.contact.id, "taken")
    credentials.generate(db, w.context, w.actor, second.id, "original")
    original = credentials.current_credential(db, w.context, second.id)
    with pytest.raises(Problem, match="usuario_en_uso"):
        credentials.generate(db, w.context, w.actor, second.id, "taken")
    db.refresh(original)
    assert original.revoked_at is None
    other = make_tenant(db)
    assert verification.verify_credential(db, TenantContext(other.id), "taken", "anything") is None


@pytest.mark.db
def test_ten_failures_lock_for_thirty_minutes_then_unlock_automatically(db, access_world):
    w = access_world
    credentials.generate(db, w.context, w.actor, w.contact.id, "ana")
    password = credentials.reveal(db, w.context, w.actor, w.contact.id).password
    row = credentials.current_credential(db, w.context, w.contact.id)
    at = datetime.now(UTC)
    for _ in range(9):
        assert verification.verify_credential(db, w.context, "ana", "wrong", now=at) is None
    assert row.failures == 9 and row.locked_until is None
    assert verification.verify_credential(db, w.context, "ana", password, now=at) == w.contact
    assert row.failures == 0
    for _ in range(10):
        assert verification.verify_credential(db, w.context, "ana", "wrong", now=at) is None
    assert row.locked_until == at + timedelta(minutes=30)
    assert verification.verify_credential(db, w.context, "ana", password, now=at) is None
    assert row.failures == 10
    assert (
        verification.verify_credential(
            db, w.context, "ana", password, now=at + timedelta(minutes=30)
        )
        == w.contact
    )
    assert row.failures == 0 and row.locked_until is None


@pytest.mark.db
@pytest.mark.parametrize("invalid", ["expired", "revoked", "inactive", "opt_out"])
def test_invalid_credential_or_contact_never_authenticates(db, access_world, invalid):
    w = access_world
    credentials.generate(db, w.context, w.actor, w.contact.id, "ana")
    password = credentials.reveal(db, w.context, w.actor, w.contact.id).password
    row = credentials.current_credential(db, w.context, w.contact.id)
    at = datetime.now(UTC)
    if invalid == "expired":
        row.created_at = at - timedelta(days=31)
        row.expires_at = at - timedelta(days=1)
    elif invalid == "revoked":
        row.revoked_at = at
    elif invalid == "inactive":
        w.contact.status = "blocked"
    else:
        db.add(
            ConsentRecord(
                tenant_id=w.tenant.id,
                contact_id=w.contact.id,
                decision="opt_out",
                source="admin_import",
                occurred_at=at,
            )
        )
    db.flush()
    assert verification.verify_credential(db, w.context, "ana", password) is None
    if invalid in {"expired", "revoked"}:
        with pytest.raises(Problem, match="password_not_available"):
            credentials.reveal(db, w.context, w.actor, w.contact.id)


@pytest.mark.db
def test_compound_contact_fk_and_session_partial_uniqueness(db, access_world):
    w = access_world
    foreign = make_tenant(db)
    at = datetime.now(UTC)
    with pytest.raises(IntegrityError), db.begin_nested():
        db.add(
            WhatsAppSession(
                tenant_id=foreign.id,
                contact_id=w.contact.id,
                phone_e164="+5215500001234",
                expires_at=at + timedelta(hours=24),
            )
        )
        db.flush()
    session = WhatsAppSession(
        tenant_id=w.tenant.id,
        contact_id=w.contact.id,
        phone_e164="+5215500001234",
        expires_at=at + timedelta(hours=24),
    )
    db.add(session)
    db.flush()
    second = Contact(tenant_id=w.tenant.id, full_name="Second", phone_e164="+5215500012345")
    db.add(second)
    db.flush()
    with pytest.raises(IntegrityError), db.begin_nested():
        db.add(
            WhatsAppSession(
                tenant_id=w.tenant.id,
                contact_id=second.id,
                phone_e164=session.phone_e164,
                expires_at=at + timedelta(hours=24),
            )
        )
        db.flush()
    with pytest.raises(IntegrityError), db.begin_nested():
        db.add(
            WhatsAppSession(
                tenant_id=w.tenant.id,
                contact_id=w.contact.id,
                phone_e164="+5215500005678",
                expires_at=at + timedelta(hours=24),
            )
        )
        db.flush()
    session.revoked_at = at
    db.flush()
    db.add(
        WhatsAppSession(
            tenant_id=w.tenant.id,
            contact_id=w.contact.id,
            phone_e164=session.phone_e164,
            expires_at=at + timedelta(hours=24),
        )
    )
    db.flush()
    assert len(db.scalars(select(WhatsAppSession)).all()) == 2
    # Son de negocio: UPDATE/DELETE permitidos, sin trigger append-only.
    db.execute(text("DELETE FROM sesiones_whatsapp WHERE revocado_en IS NOT NULL"))
    assert len(db.scalars(select(WhatsAppSession)).all()) == 1
