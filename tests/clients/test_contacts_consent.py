"""Validacion E.164, privacidad por rol e historico append-only real."""

from datetime import UTC, datetime, timedelta

import psycopg
import pytest
from sqlalchemy import select

from lockus.db.models.customers import ConsentRecord
from tests.clients.conftest import make_world
from tests.support.client import csrf_headers, login_as
from tests.support.factories import make_user

pytestmark = pytest.mark.db


@pytest.mark.parametrize(
    "phone",
    ["5215512345678", "+0123456789", "+1234567", "+1234567890123456", "+12 345678", "+12345678\n"],
)
async def test_e164_rejected_with_problem_json(client, world, phone):
    await login_as(client, world.actor)
    response = await client.post(
        "/api/v1/contacts",
        headers=csrf_headers(client),
        json={"full_name": "Synthetic", "phone_e164": phone},
    )
    assert response.status_code == 422, response.text
    assert response.json()["code"] == "validation_error"
    assert response.headers["content-type"] == "application/problem+json"


async def test_contacts_unique_per_tenant_and_patch_validation(db, client, world):
    foreign = make_world(db)
    assert foreign.contact.phone_e164 == world.contact.phone_e164
    await login_as(client, world.actor)
    duplicate = await client.post(
        "/api/v1/contacts",
        headers=csrf_headers(client),
        json={"full_name": "Duplicate", "phone_e164": world.contact.phone_e164},
    )
    assert duplicate.status_code == 409 and duplicate.json()["code"] == "conflict"
    created = await client.post(
        "/api/v1/contacts",
        headers=csrf_headers(client),
        json={"full_name": "Second", "phone_e164": "+12345678"},
    )
    assert created.status_code == 201
    path = f"/api/v1/contacts/{created.json()['id']}"
    for data in (
        {"phone_e164": "bad"},
        {"phone_e164": None},
        {"full_name": None},
        {"status": None},
    ):
        response = await client.patch(path, headers=csrf_headers(client), json=data)
        assert response.status_code == 422 and response.json()["code"] == "validation_error"
    collision = await client.patch(
        path, headers=csrf_headers(client), json={"phone_e164": world.contact.phone_e164}
    )
    assert collision.status_code == 409 and collision.json()["code"] == "conflict"
    updated = await client.patch(
        path, headers=csrf_headers(client), json={"status": "blocked", "full_name": "Changed"}
    )
    assert updated.status_code == 200 and updated.json()["status"] == "blocked"
    filtered = (await client.get("/api/v1/contacts?q=Changed")).json()
    assert [r["id"] for r in filtered["items"]] == [created.json()["id"]]
    page = (await client.get("/api/v1/contacts?limit=1")).json()
    assert page["next_cursor"] and page["items"][0]["id"] == created.json()["id"]
    last = (
        await client.get("/api/v1/contacts", params={"limit": 1, "cursor": page["next_cursor"]})
    ).json()
    assert last["next_cursor"] is None and last["items"][0]["id"] == str(world.contact.id)


@pytest.mark.parametrize(
    "role,expected",
    [("viewer", "+52xxxxxxx5678"), ("operator", "+5215512345678"), ("admin", "+5215512345678")],
)
async def test_phone_mask_on_all_contact_reads_and_role_enforcement(
    db, client, world, role, expected
):
    actor = make_user(db, world.tenant, role=role)
    await login_as(client, actor)
    detail = await client.get(f"/api/v1/contacts/{world.contact.id}")
    listed = await client.get("/api/v1/contacts")
    assert detail.json()["phone_e164"] == listed.json()["items"][0]["phone_e164"] == expected
    mutation = await client.patch(
        f"/api/v1/contacts/{world.contact.id}",
        headers=csrf_headers(client),
        json={"full_name": "Changed"},
    )
    assert mutation.status_code == (403 if role == "viewer" else 200)
    history = await client.get(f"/api/v1/contacts/{world.contact.id}/consents")
    assert history.status_code == (403 if role == "viewer" else 200)


async def test_current_consent_is_latest_event_with_stable_tie_break_and_history(db, client, world):
    await login_as(client, world.actor)
    contact_path = f"/api/v1/contacts/{world.contact.id}"
    assert (await client.get(contact_path)).json()["current_consent"] is None
    occurred = datetime.now(UTC) - timedelta(minutes=5)
    decisions = [
        ("opt_in", occurred),
        ("opt_out", occurred + timedelta(minutes=1)),
        ("opt_in", occurred - timedelta(minutes=1)),
    ]
    ids = []
    for decision, at in decisions:
        response = await client.post(
            contact_path + "/consents",
            headers=csrf_headers(client),
            json={
                "decision": decision,
                "source": "web_form",
                "evidence": "Synthetic evidence",
                "occurred_at": at.isoformat(),
            },
        )
        assert response.status_code == 201, response.text
        ids.append(response.json()["id"])
        assert response.json()["recorded_by"] == str(world.actor.id)
    assert (await client.get(contact_path)).json()["current_consent"] == "opt_out"
    history = (await client.get(contact_path + "/consents")).json()
    assert {r["id"] for r in history["items"]} == set(ids)
    first = (await client.get(contact_path + "/consents?limit=2")).json()
    second = (
        await client.get(
            contact_path + "/consents", params={"cursor": first["next_cursor"], "limit": 2}
        )
    ).json()
    assert [r["id"] for r in first["items"] + second["items"]] == ids[::-1]
    assert second["next_cursor"] is None
    tied = await client.post(
        contact_path + "/consents",
        headers=csrf_headers(client),
        json={
            "decision": "opt_in",
            "source": "whatsapp_reply",
            "occurred_at": decisions[1][1].isoformat(),
        },
    )
    assert tied.status_code == 201
    assert (await client.get(contact_path)).json()["current_consent"] == "opt_in"
    assert len(db.scalars(select(ConsentRecord)).all()) == len(decisions) + 1


@pytest.mark.parametrize("operation", ["UPDATE", "DELETE"])
@pytest.mark.parametrize("purge", [False, True])
def test_consent_trigger_sqlstate_23001_and_no_purge_escape(db, world, clean_db, operation, purge):
    row = ConsentRecord(
        tenant_id=world.tenant.id,
        contact_id=world.contact.id,
        decision="opt_in",
        source="customer_contract",
        occurred_at=datetime.now(UTC),
    )
    db.add(row)
    db.commit()
    with psycopg.connect(clean_db.replace("postgresql+psycopg://", "postgresql://")) as conn:
        with pytest.raises(psycopg.errors.RestrictViolation) as error, conn.transaction():
            if purge:
                conn.execute("SET LOCAL lockus.allow_purge = 'on'")
            statement = (
                "UPDATE registros_consentimiento SET decision='opt_out' WHERE id=%s"
                if operation == "UPDATE"
                else "DELETE FROM registros_consentimiento WHERE id=%s"
            )
            conn.execute(statement, (row.id,))
        assert error.value.sqlstate == "23001"
        assert error.value.diag.message_primary == "registros_consentimiento es append-only"
        assert conn.execute(
            "SELECT decision FROM registros_consentimiento WHERE id=%s", (row.id,)
        ).fetchone() == ("opt_in",)


@pytest.mark.parametrize(
    "override",
    [{"decision": "unknown"}, {"source": "unknown"}, {"occurred_at": "2026-01-01T00:00:00"}],
)
async def test_consent_contract_rejects_invalid_data(client, world, override):
    await login_as(client, world.actor)
    response = await client.post(
        f"/api/v1/contacts/{world.contact.id}/consents",
        headers=csrf_headers(client),
        json={
            "decision": "opt_in",
            "source": "admin_import",
            "occurred_at": datetime.now(UTC).isoformat(),
            **override,
        },
    )
    assert response.status_code == 422 and response.json()["code"] == "validation_error"
