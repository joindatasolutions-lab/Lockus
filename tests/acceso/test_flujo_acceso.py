"""Full Meta-to-fixed-reply flow, without models or tools before authentication."""

import uuid
from datetime import UTC, datetime, timedelta
from unittest.mock import Mock

import pytest
from sqlalchemy import select, text

from lockus.core.logging import mask_phone
from lockus.db.base import Base
from lockus.db.models.ai import AIRun, AIToolExecution
from lockus.db.models.core import AuditLog
from lockus.db.models.customers import ConsentRecord
from lockus.db.models.messaging import InboundMessage
from lockus.db.models.queue import InboxEvent, OutboxEvent
from lockus.db.models.whatsapp_access import WhatsAppSession
from lockus.messaging.fake import FakeWhatsAppProvider
from lockus.messaging.inbound import process_meta
from lockus.messaging.worker import process_send
from lockus.queue.inbox import HANDLERS, drain_batch
from lockus.queue.pubsub import get_publisher
from lockus.security.meta_payload import seal_meta_item
from tests.acceso.flow_helpers import (
    PASSWORD,
    USERNAME,
    make_credential,
    menu_body,
    replies,
    success_body,
)

PHONE = "+525555555584"


def incoming(db, world, body, *, wamid=None):
    row = InboxEvent(
        id=uuid.uuid7(),
        tenant_id=world.tenant.id,
        source="meta",
        dedupe_key=f"synthetic:{wamid or uuid.uuid7()}",
        payload={
            "kind": "messages",
            **seal_meta_item(
                {
                    "id": wamid or str(uuid.uuid7()),
                    "from": PHONE,
                    "type": "text",
                    "timestamp": str(int(datetime.now(UTC).timestamp())),
                    "text": {"body": body},
                }
            ),
        },
    )
    db.add(row)
    db.commit()
    process_meta(row)
    db.expire_all()
    return row


def assert_no_secret(db, secret):
    quote = db.get_bind().dialect.identifier_preparer.quote
    for table in Base.metadata.sorted_tables:
        stored = db.scalars(text(f"SELECT row_to_json(t)::text FROM {quote(table.name)} AS t"))
        assert all(secret not in value for value in stored), table.name


@pytest.mark.parametrize("existing", [False, True])
def test_username_prompt_is_identical_regardless_of_existence(
    access_world, db, monkeypatch, existing
):
    make_credential(db, access_world, monkeypatch)
    gateway = Mock()
    monkeypatch.setattr("lockus.messaging.inbound.answer_inbound", gateway)
    first = incoming(db, access_world, "Hola")
    choice = incoming(db, access_world, "1")
    second = incoming(db, access_world, USERNAME if existing else "unknown.synthetic")
    assert [item.body_rendered for item in replies(db, access_world, PHONE)] == [
        menu_body(),
        "¡Perfecto! Para ayudarte necesito confirmar quién eres. Escribe tu usuario de LOCKUS.",
        "Gracias. Ahora escribe tu contraseña.",
    ]
    assert first.payload["item"] == choice.payload["item"] == second.payload["item"] == "***"
    assert db.scalar(select(InboundMessage)) is None
    assert db.scalar(select(AIRun)) is None and db.scalar(select(AIToolExecution)) is None
    gateway.assert_not_called()


@pytest.mark.parametrize("shortcut", [False, True])
def test_success_from_different_number_redacts_every_body(
    access_world, db, monkeypatch, caplog, shortcut
):
    make_credential(db, access_world, monkeypatch)
    gateway = Mock()
    monkeypatch.setattr("lockus.messaging.inbound.answer_inbound", gateway)
    if shortcut:
        row = incoming(db, access_world, f"ACCESO {USERNAME} {PASSWORD}")
    else:
        incoming(db, access_world, "Hola")
        incoming(db, access_world, "3")
        incoming(db, access_world, USERNAME)
        row = incoming(db, access_world, PASSWORD)
    expected = success_body(access_world, None if shortcut else "equipos")
    if not shortcut:
        assert expected.endswith(
            "Dime la marca y el modelo del equipo GPS y te digo si funciona con la plataforma."
        )
    auth = db.scalar(select(WhatsAppSession))
    assert auth.contact_id == access_world.contact.id
    assert auth.phone_e164 == PHONE != access_world.contact.phone_e164
    assert auth.revoked_at is None
    assert auth.expires_at - auth.started_at == timedelta(hours=24)
    assert replies(db, access_world, PHONE)[-1].body_rendered == expected
    assert row.payload == {"kind": "messages", "item": "***"}
    assert db.scalar(select(InboundMessage)) is None
    gateway.assert_not_called()
    audit = db.scalar(select(AuditLog).where(AuditLog.action == "acceso_whatsapp.ok"))
    assert audit.detail == {"contact_id": str(access_world.contact.id), "phone": mask_phone(PHONE)}
    assert_no_secret(db, PASSWORD)
    assert PASSWORD not in caplog.text
    provider = FakeWhatsAppProvider()
    access_world.tenant.test_mode = False
    db.commit()
    monkeypatch.setattr("lockus.messaging.worker.configured_provider", lambda _: provider)
    monkeypatch.setitem(HANDLERS, "send_message", process_send)
    drain_batch(OutboxEvent, get_publisher())
    assert {"to": PHONE, "body": expected} in provider.sent
    assert all(message["to"] == PHONE for message in provider.sent)
    # Ordinary messages now resolve the contact from the session, not contactos.telefono_e164.
    incoming(db, access_world, "Pregunta de flota")
    assert gateway.call_count == 1
    inbound = db.scalar(select(InboundMessage))
    assert inbound.contact_id == access_world.contact.id and inbound.body == "Pregunta de flota"


@pytest.mark.parametrize(
    "cause", ["unknown", "password", "expired", "revoked", "locked", "inactive", "consent"]
)
def test_every_failure_has_same_text_no_tools_no_body(access_world, db, monkeypatch, caplog, cause):
    credential = make_credential(db, access_world, monkeypatch)
    now = datetime.now(UTC)
    username, password = USERNAME, PASSWORD
    if cause == "unknown":
        username = "unknown.synthetic"
    elif cause == "password":
        password = "WrongSyntheticSecret89"
    elif cause == "expired":
        credential.created_at = now - timedelta(days=2)
        credential.expires_at = now - timedelta(days=1)
    elif cause == "revoked":
        credential.revoked_at = now
    elif cause == "locked":
        credential.locked_until = now + timedelta(minutes=30)
    elif cause == "inactive":
        access_world.contact.status = "blocked"
    elif cause == "consent":
        db.add(
            ConsentRecord(
                tenant_id=access_world.tenant.id,
                contact_id=access_world.contact.id,
                decision="opt_out",
                source="admin_import",
                occurred_at=now,
            )
        )
    gateway = Mock()
    monkeypatch.setattr("lockus.messaging.inbound.answer_inbound", gateway)
    row = incoming(db, access_world, f"ACCESO {username} {password}")
    assert replies(db, access_world, PHONE)[-1].body_rendered == (
        "El usuario o la contraseña no coinciden. Escribe tu usuario para intentarlo de nuevo."
    )
    assert db.scalar(select(WhatsAppSession)) is None
    assert db.scalar(select(InboundMessage)) is None
    assert db.scalar(select(AIRun)) is None and db.scalar(select(AIToolExecution)) is None
    gateway.assert_not_called()
    audits = list(db.scalars(select(AuditLog).where(AuditLog.action == "acceso_whatsapp.fallo")))
    assert len(audits) == 1
    assert audits[0].detail["phone"] == mask_phone(PHONE)
    assert audits[0].detail["contact_id"] == (
        None if cause == "unknown" else str(access_world.contact.id)
    )
    assert row.payload["item"] == "***"
    assert_no_secret(db, password)
    assert password not in caplog.text


def test_unknown_user_runs_dummy_argon_verification(access_world, db, monkeypatch):
    make_credential(db, access_world, monkeypatch)
    from lockus.domain.whatsapp_access import verification

    original = verification.verify_password
    verify = Mock(wraps=original)
    monkeypatch.setattr(verification, "verify_password", verify)
    incoming(db, access_world, f"ACCESO unknown.synthetic {PASSWORD}")
    verify.assert_called_once_with(None, PASSWORD)


def test_repeated_processed_inbox_cannot_authenticate_or_count_twice(access_world, db, monkeypatch):
    make_credential(db, access_world, monkeypatch)
    row = incoming(db, access_world, f"ACCESO {USERNAME} wrong")
    # Redacted inbox rows retain their dedupe keys beyond the sender state's 24 h retention.
    before = list(db.scalars(select(OutboxEvent.id)))
    process_meta(row)
    assert list(db.scalars(select(OutboxEvent.id))) == before
    assert len(list(db.scalars(select(AuditLog)))) == 1
    assert row.payload == {"kind": "messages", "item": "***"}


def test_access_shortcut_with_existing_session_never_reaches_agent(
    access_world, db, monkeypatch, caplog
):
    make_credential(db, access_world, monkeypatch)
    incoming(db, access_world, f"ACCESO {USERNAME} {PASSWORD}")
    gateway = Mock()
    monkeypatch.setattr("lockus.messaging.inbound.answer_inbound", gateway)
    incoming(db, access_world, f"ACCESO {USERNAME} {PASSWORD}")
    gateway.assert_not_called()
    assert db.scalar(select(InboundMessage)) is None
    assert_no_secret(db, PASSWORD)
    assert PASSWORD not in caplog.text


def test_password_pasted_as_username_is_never_stored_in_clear(
    access_world, db, monkeypatch, caplog
):
    make_credential(db, access_world, monkeypatch)
    secret = "syntheticsecret89"
    incoming(db, access_world, "Hola")
    incoming(db, access_world, "1")
    row = incoming(db, access_world, secret)
    assert row.payload["item"] == "***"
    assert_no_secret(db, secret)
    assert secret not in caplog.text
