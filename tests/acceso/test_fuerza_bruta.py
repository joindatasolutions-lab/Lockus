"""Password attempt limits, duplicate delivery and fixed access responses."""

from datetime import UTC, datetime, timedelta
from unittest.mock import Mock

import pytest

from lockus.core.config import get_settings
from lockus.messaging import access
from lockus.messaging.access_menu import option_for
from tests.acceso.flow_helpers import (
    PASSWORD,
    USERNAME,
    get_state,
    make_credential,
    menu_body,
    replies,
    send,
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


def test_menu_and_each_wialon_link_are_sent_after_forty_replies(access_world, db, monkeypatch):
    now = datetime.now(UTC)
    link_base = "https://ingress.invalid/acceso/wialon/"
    monkeypatch.setattr(get_settings(), "WIALON_INGRESS_PUBLIC_URL", "https://ingress.invalid")
    for index in range(40):
        send(db, access_world, PHONE, "CANCELAR", now=now - timedelta(minutes=40 - index))
    assert len(replies(db, access_world, PHONE)) == 40

    send(db, access_world, PHONE, "Hola", now=now)
    assert replies(db, access_world, PHONE)[-1].body_rendered == menu_body()
    for index in range(8):
        send(db, access_world, PHONE, "ENTRAR", now=now + timedelta(seconds=index + 1))
    bodies = [row.body_rendered for row in replies(db, access_world, PHONE)[41:]]
    assert len(bodies) == 8
    assert all(link_base in body for body in bodies)
    assert len(set(bodies)) == 8


def test_password_lock_still_allows_menu_and_wialon(access_world, db, monkeypatch):
    now = datetime.now(UTC)
    settings = get_settings()
    monkeypatch.setattr(settings, "WIALON_INGRESS_PUBLIC_URL", "https://ingress.invalid")
    make_credential(db, access_world, monkeypatch, now=now)
    for _ in range(settings.WHATSAPP_ACCESS_MAX_ATTEMPTS):
        send(db, access_world, PHONE, f"ACCESO {USERNAME} wrong", now=now)

    locked_at = now + timedelta(minutes=29)
    send(db, access_world, PHONE, f"ACCESO {USERNAME} {PASSWORD}", now=locked_at)
    assert access.active_session(db, access_world.tenant.id, PHONE, locked_at) is None
    send(db, access_world, PHONE, "Hola", now=locked_at + timedelta(seconds=1))
    send(db, access_world, PHONE, "ENTRAR", now=locked_at + timedelta(seconds=2))
    outbound = replies(db, access_world, PHONE)
    assert len(outbound) == settings.WHATSAPP_ACCESS_MAX_ATTEMPTS + 2
    assert outbound[-2].body_rendered == menu_body()
    assert "https://ingress.invalid/acceso/wialon/" in outbound[-1].body_rendered
    assert get_state(db, access_world, PHONE).locked_until == now + timedelta(minutes=30)


@pytest.mark.parametrize("initial", ["fresh", "expired", "current"])
def test_number_requests_link_from_any_menu_state(access_world, db, monkeypatch, initial):
    now = datetime.now(UTC)
    monkeypatch.setattr(get_settings(), "WIALON_INGRESS_PUBLIC_URL", "https://ingress.invalid")
    if initial != "fresh":
        send(db, access_world, PHONE, "Inicio", now=now - timedelta(minutes=2))
        state = get_state(db, access_world, PHONE)
        send(db, access_world, PHONE, "Hola", now=now - timedelta(minutes=1))
        if initial == "expired":
            state.expires_at = now
    send(db, access_world, PHONE, "1", now=now)
    outbound = replies(db, access_world, PHONE)
    assert [row.body_rendered for row in outbound[:-1]] == [menu_body()] * (
        0 if initial == "fresh" else 2
    )
    assert outbound[-1].body_rendered.startswith(
        "Para continuar con dudas sobre la plataforma, inicia sesión"
    )


@pytest.mark.parametrize(
    "greeting",
    ["HÓLA", "Buenas", "BUENOS DÍAS", "Buenas tardes", "Buenas noches", "menú", "Inicio"],
)
def test_greetings_show_menu(access_world, db, greeting):
    now = datetime.now(UTC)
    send(db, access_world, PHONE, "Hola", now=now)
    send(db, access_world, PHONE, greeting, now=now)
    assert replies(db, access_world, PHONE)[-1].body_rendered == menu_body()


def test_invalid_option_repeats_menu_without_advancing(access_world, db):
    now = datetime.now(UTC)
    for answer in ("9", "uno", "1 2", USERNAME):
        send(db, access_world, PHONE, answer, now=now)
        assert get_state(db, access_world, PHONE).status == "esperando_opcion"
        assert replies(db, access_world, PHONE)[-1].body_rendered == menu_body("menu_invalido")


def test_active_session_gets_option_text_without_link(access_world, db, monkeypatch):
    now = datetime.now(UTC)
    make_credential(db, access_world, monkeypatch, now=now)
    send(db, access_world, PHONE, f"ACCESO {USERNAME} {PASSWORD}", now=now)
    for number in ("1", "2", "3"):
        assert send(db, access_world, PHONE, number, now=now) is None
        assert replies(db, access_world, PHONE)[-1].body_rendered == option_for(number).after_login
