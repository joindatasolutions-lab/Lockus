"""Meta access bodies are encrypted before persistence and discarded after use."""

import json
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
from cryptography.fernet import Fernet
from sqlalchemy import select, text

from lockus.db.base import Base
from lockus.db.models.capture import TestNumber as AllowedNumber
from lockus.db.models.queue import InboxEvent
from lockus.ops.test_console import simulate
from lockus.queue import inbox
from lockus.security import password_vault
from lockus.security.meta_payload import open_meta_item, redact_meta_payload, seal_meta_item
from lockus.services.meta_ingress import persist_meta


@pytest.fixture
def payload_key(monkeypatch):
    settings = SimpleNamespace(PASSWORD_ENCRYPTION_KEY=Fernet.generate_key().decode())
    monkeypatch.setattr(password_vault, "get_settings", lambda: settings)


def test_encrypted_item_roundtrip_and_redaction(payload_key, caplog):
    secret = "SyntheticSecret89"
    item = {"id": "wamid.synthetic", "text": {"body": f"ACCESO usuario {secret}"}}
    payload = {"kind": "messages", **seal_meta_item(item)}
    assert secret not in json.dumps(payload)
    assert open_meta_item(payload) == item
    assert redact_meta_payload(payload) == {"kind": "messages", "item": "***"}
    assert secret not in caplog.text


def test_tampering_raises_only_stable_error(payload_key, caplog):
    with pytest.raises(ValueError, match="^invalid_meta_payload$"):
        open_meta_item({"encrypted_item": "SyntheticSecret89"})
    assert "SyntheticSecret89" not in caplog.text


def test_legacy_raw_payload_is_encrypted_even_when_processing_fails(
    access_world, db, payload_key, caplog
):
    from lockus.messaging.inbound import process_meta

    secret = "SyntheticSecret89"
    row = InboxEvent(
        tenant_id=access_world.tenant.id,
        source="meta",
        dedupe_key="synthetic-legacy-invalid-timestamp",
        payload={
            "kind": "messages",
            "item": {"timestamp": "invalid", "text": {"body": secret}},
        },
    )
    db.add(row)
    db.commit()
    with pytest.raises(ValueError, match="^invalid_timestamp$"):
        process_meta(row)
    db.expire_all()
    assert secret not in json.dumps(row.payload)
    assert open_meta_item(row.payload)["text"] == {"body": secret}
    assert secret not in caplog.text


@pytest.mark.parametrize("failed", [False, True])
def test_queue_redacts_on_success_and_keeps_cipher_for_retry(payload_key, monkeypatch, failed):
    payload = {"kind": "messages", **seal_meta_item({"text": {"body": "SyntheticSecret89"}})}
    row = InboxEvent(source="meta", payload=payload)
    session = MagicMock()
    session_scope = MagicMock()
    session_scope.return_value.__enter__.return_value = session
    monkeypatch.setattr(inbox, "session_scope", session_scope)
    monkeypatch.setattr(inbox, "claim_batch", lambda *args: [row])
    monkeypatch.setattr(inbox, "get_settings", lambda: SimpleNamespace(OUTBOX_LEASE_SECONDS=30))
    statement = MagicMock()
    monkeypatch.setattr(inbox, "owned_update", lambda event: statement)
    failure = MagicMock()
    monkeypatch.setattr(inbox, "fail", failure)

    def handler(event):
        assert open_meta_item(event.payload)["text"] == {"body": "SyntheticSecret89"}
        if failed:
            raise RuntimeError("SyntheticSecret89")

    monkeypatch.setitem(inbox.HANDLERS, "meta", handler)
    publisher = MagicMock()
    assert inbox.drain_batch(InboxEvent, publisher) == 1
    if failed:
        failure.assert_called_once_with(row, "handler_failed", publisher=publisher)
        statement.values.assert_not_called()
        assert open_meta_item(row.payload)["text"] == {"body": "SyntheticSecret89"}
    else:
        assert statement.values.call_args.kwargs["payload"] == {
            "kind": "messages",
            "item": "***",
        }


def test_ingress_never_persists_access_body_in_any_column(access_world, db, payload_key, caplog):
    secret = "SyntheticSecret89"
    tenant = access_world.tenant
    tenant.meta_phone_number_id = "synthetic-phone-redaction"
    db.commit()
    item = {
        "id": "wamid.synthetic-redaction",
        "from": "5215512345678",
        "type": "text",
        "text": {"body": f"ACCESO usuario {secret}"},
    }
    data = {
        "entry": [
            {
                "changes": [
                    {
                        "value": {
                            "metadata": {"phone_number_id": tenant.meta_phone_number_id},
                            "messages": [item],
                        }
                    }
                ]
            }
        ]
    }
    ids = persist_meta(data)
    assert persist_meta(data) == ids
    row = db.scalar(select(InboxEvent).where(InboxEvent.id == ids[0]))
    assert row is not None
    assert open_meta_item(row.payload) == item
    assert "encrypted_item" in row.payload
    # Inspect every stored column, including capture, audit, queue and JSON fields.
    quote = db.get_bind().dialect.identifier_preparer.quote
    for table in Base.metadata.sorted_tables:
        values = db.scalars(text(f"SELECT row_to_json(t)::text FROM {quote(table.name)} AS t"))
        assert all(secret not in value for value in values), table.name
    assert secret not in caplog.text


def test_console_simulation_encrypts_access_body_before_queue(
    access_world, db, payload_key, caplog
):
    secret = "SyntheticSecret89"
    phone = "+525555555589"
    db.add(AllowedNumber(tenant_id=access_world.tenant.id, phone_e164=phone))
    db.flush()
    run = simulate(
        db, access_world.tenant.id, access_world.actor.id, phone, f"ACCESO usuario {secret}"
    )
    db.flush()
    row = db.scalar(select(InboxEvent).where(InboxEvent.test_run_id == run))
    assert row is not None
    assert open_meta_item(row.payload)["text"] == {"body": f"ACCESO usuario {secret}"}
    quote = db.get_bind().dialect.identifier_preparer.quote
    for table in Base.metadata.sorted_tables:
        values = db.scalars(text(f"SELECT row_to_json(t)::text FROM {quote(table.name)} AS t"))
        assert all(secret not in value for value in values), table.name
    assert secret not in caplog.text
