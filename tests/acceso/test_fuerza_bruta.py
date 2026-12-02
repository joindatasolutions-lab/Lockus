"""Persistent attempt limits, duplicate delivery and bounded fixed responses."""

from datetime import UTC, datetime, timedelta
from unittest.mock import Mock

from lockus.messaging import access
from lockus.security.password_vault import decrypt_password
from tests.acceso.flow_helpers import (
    PASSWORD,
    USERNAME,
    get_state,
    make_credential,
    menu_body,
    replies,
    send,
    success_body,
)

PHONE = "+525555555581"


def test_duplicate_wamid_never_advances_or_counts_failure(access_world, db, monkeypatch):
    now = datetime.now(UTC)
    verify = Mock(return_value=None)
    monkeypatch.setattr(access, "verify_credential", verify)
    send(db, access_world, PHONE, "Hola", now=now, wamid="same-first")
    send(db, access_world, PHONE, USERNAME, now=now, wamid="same-first")
    state = get_state(db, access_world, PHONE)
    assert state.status == "esperando_opcion" and state.attempts == 0
    assert len(replies(db, access_world, PHONE)) == 1
    send(db, access_world, PHONE, f"ACCESO {USERNAME} wrong", now=now, wamid="same-fail")
    send(db, access_world, PHONE, f"ACCESO {USERNAME} wrong", now=now, wamid="same-fail")
    assert state.attempts == 1
    assert verify.call_count == 1
    assert len(replies(db, access_world, PHONE)) == 2


def test_five_sender_failures_block_thirty_minutes_without_verify_or_reply(
    access_world,
    db,
    monkeypatch,
):
    now = datetime.now(UTC)
    verify = Mock(return_value=None)
    monkeypatch.setattr(access, "verify_credential", verify)
    for _ in range(5):
        send(db, access_world, PHONE, f"ACCESO {USERNAME} wrong", now=now)
    state = get_state(db, access_world, PHONE)
    assert state.attempts == 5 and state.locked_until == now + timedelta(minutes=30)
    count = len(replies(db, access_world, PHONE))
    send(db, access_world, PHONE, f"ACCESO {USERNAME} wrong", now=now + timedelta(minutes=29))
    assert verify.call_count == 5
    assert len(replies(db, access_world, PHONE)) == count
    send(db, access_world, PHONE, f"ACCESO {USERNAME} wrong", now=now + timedelta(minutes=30))
    assert verify.call_count == 6 and state.attempts == 1 and state.locked_until is None


def test_credential_ten_failures_across_senders_and_unlock_after_thirty_minutes(
    access_world,
    db,
    monkeypatch,
):
    now = datetime.now(UTC)
    credential = make_credential(db, access_world, monkeypatch, now=now)
    for index in range(10):
        send(db, access_world, f"+5255555556{index:02}", f"ACCESO {USERNAME} wrong", now=now)
    db.refresh(credential)
    assert credential.failures == 10
    assert credential.locked_until == now + timedelta(minutes=30)
    send(db, access_world, PHONE, f"ACCESO {USERNAME} {PASSWORD}", now=now + timedelta(minutes=29))
    assert access.active_session(db, access_world.tenant.id, PHONE, now) is None
    later = now + timedelta(minutes=30)
    send(db, access_world, PHONE, f"ACCESO {USERNAME} {PASSWORD}", now=later)
    db.refresh(credential)
    assert credential.failures == 0 and credential.locked_until is None
    assert access.active_session(db, access_world.tenant.id, PHONE, later) is not None


def test_ten_prompts_per_twenty_four_hours(access_world, db):
    now = datetime.now(UTC)
    for _ in range(12):
        send(db, access_world, PHONE, "CANCELAR", now=now)
    state = get_state(db, access_world, PHONE)
    assert state.access_prompts == 10
    assert len(replies(db, access_world, PHONE)) == 10
    send(db, access_world, PHONE, "CANCELAR", now=now + timedelta(hours=24, seconds=1))
    assert state.access_prompts == 1
    assert len(replies(db, access_world, PHONE)) == 11


def test_cancel_and_ten_minute_expiry_discard_candidate(access_world, db):
    now = datetime.now(UTC)
    send(db, access_world, PHONE, "Hola", now=now)
    send(db, access_world, PHONE, "1", now=now)
    send(db, access_world, PHONE, USERNAME, now=now)
    state = get_state(db, access_world, PHONE)
    assert state.status == "esperando_contrasena"
    assert decrypt_password(state.candidate_username) == USERNAME
    send(db, access_world, PHONE, "CANCELAR", now=now)
    assert state.status == "esperando_opcion" and state.candidate_username is None
    assert state.selected_option is None
    send(db, access_world, PHONE, "2", now=now)
    send(db, access_world, PHONE, USERNAME, now=now)
    assert state.selected_option == "flotilla"
    send(db, access_world, PHONE, PASSWORD, now=now + timedelta(minutes=10, seconds=1))
    assert state.status == "esperando_opcion" and state.candidate_username is None
    assert state.selected_option is None and state.attempts == 0
    assert replies(db, access_world, PHONE)[-1].body_rendered == menu_body()


def test_invalid_option_repeats_menu_without_advancing(access_world, db):
    now = datetime.now(UTC)
    send(db, access_world, PHONE, "Hola", now=now)
    for answer in ("9", "uno", "1 2", USERNAME):
        send(db, access_world, PHONE, answer, now=now)
        assert get_state(db, access_world, PHONE).status == "esperando_opcion"
        assert replies(db, access_world, PHONE)[-1].body_rendered == menu_body("menu_invalido")
    send(db, access_world, PHONE, " 2 ", now=now)
    state = get_state(db, access_world, PHONE)
    assert state.status == "esperando_usuario" and state.selected_option == "flotilla"


def test_failure_keeps_option_and_success_clears_it(access_world, db, monkeypatch):
    now = datetime.now(UTC)
    make_credential(db, access_world, monkeypatch, now=now)
    for text in ("Hola", "1", USERNAME, "wrong"):
        send(db, access_world, PHONE, text, now=now)
    state = get_state(db, access_world, PHONE)
    assert state.status == "esperando_usuario" and state.selected_option == "plataforma"
    send(db, access_world, PHONE, USERNAME, now=now)
    send(db, access_world, PHONE, PASSWORD, now=now)
    assert state.selected_option is None
    assert replies(db, access_world, PHONE)[-1].body_rendered == success_body(
        access_world, "plataforma"
    )
