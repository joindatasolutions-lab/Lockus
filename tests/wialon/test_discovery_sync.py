"""Offline inventory discovery is repeatable."""

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from lockus.db.models.wialon import Unit, WialonAccount, WialonIntegration, WialonResource
from lockus.integrations.wialon.discovery import discovery
from lockus.integrations.wialon.fake import FakeWialonClient
from lockus.integrations.wialon.sync import sync_units
from tests.clients.conftest import app, client, db  # noqa: F401
from tests.support.client import csrf_headers, login_as
from tests.support.factories import make_tenant, make_user


def test_discovery_is_idempotent(clean_db: str) -> None:
    from sqlalchemy import create_engine

    engine = create_engine(clean_db)
    with Session(engine) as db:  # noqa: F811
        tenant = make_tenant(db)
        integration = WialonIntegration(
            tenant_id=tenant.id,
            name="synthetic",
            base_url="https://synthetic.invalid",
            secret_ref="TEST_TOKEN",
            webhook_secret_ref="TEST_WEBHOOK",
        )
        db.add(integration)
        db.flush()
        for _ in range(2):
            discovery(db, integration, FakeWialonClient())
        sync_units(db, integration.id)
        assert db.scalar(select(func.count()).select_from(Unit)) == 1
        assert db.scalar(select(func.count()).select_from(WialonAccount)) == 1
        assert db.scalar(select(func.count()).select_from(WialonResource)) == 1
        assert db.scalar(select(WialonAccount.status)) == "observed"
        assert db.scalar(select(WialonAccount.external_id)) == "1"
        assert db.scalar(select(Unit.last_synced_at)) is not None
    engine.dispose()


async def test_admin_api_is_tenant_scoped_and_validates(db, client) -> None:  # noqa: F811
    first = make_tenant(db)
    second = make_tenant(db)
    admin = make_user(db, first, role="admin")
    foreign = WialonIntegration(
        tenant_id=second.id,
        name="foreign",
        base_url="https://synthetic.invalid",
        secret_ref="TEST_TOKEN",
        webhook_secret_ref="TEST_WEBHOOK",
    )
    db.add(foreign)
    db.commit()
    await login_as(client, admin)
    data = {
        "name": "test",
        "base_url": "https://synthetic.invalid",
        "secret_ref": "TEST_TOKEN",
        "webhook_secret_ref": "TEST_WEBHOOK",
    }
    bad = await client.post(
        "/api/v1/wialon-integrations",
        headers=csrf_headers(client),
        json={**data, "secret_ref": "token"},
    )
    assert bad.status_code == 422
    created = await client.post(
        "/api/v1/wialon-integrations", headers=csrf_headers(client), json=data
    )
    assert created.status_code == 201
    assert "synthetic-session" not in created.text
    second_created = await client.post(
        "/api/v1/wialon-integrations", headers=csrf_headers(client), json={**data, "name": "two"}
    )
    assert second_created.status_code == 201
    page = (await client.get("/api/v1/wialon-integrations?limit=1")).json()
    assert len(page["items"]) == 1 and page["next_cursor"]
    next_page = (
        await client.get(
            "/api/v1/wialon-integrations", params={"cursor": page["next_cursor"], "limit": 1}
        )
    ).json()
    assert len(next_page["items"]) == 1 and next_page["next_cursor"] is None
    foreign_result = await client.patch(
        f"/api/v1/wialon-integrations/{foreign.id}",
        headers=csrf_headers(client),
        json={"name": "other"},
    )
    assert foreign_result.status_code == 404
    discovered = await client.post(
        f"/api/v1/wialon-integrations/{created.json()['id']}/discovery",
        headers=csrf_headers(client),
    )
    assert discovered.status_code == 200
    account = db.scalar(select(WialonAccount).where(WialonAccount.tenant_id == first.id))
    assert account is not None
    confirmed = await client.patch(
        f"/api/v1/wialon-accounts/{account.id}",
        headers=csrf_headers(client),
        json={"status": "confirmed"},
    )
    assert confirmed.status_code == 200 and confirmed.json()["status"] == "confirmed"
    viewer = make_user(db, first, role="viewer")
    await login_as(client, viewer)
    denied = await client.get("/api/v1/wialon-integrations")
    assert denied.status_code == 403


def test_discovery_consumes_multiple_pages(clean_db: str) -> None:
    from sqlalchemy import create_engine

    engine = create_engine(clean_db)
    with Session(engine) as db:  # noqa: F811
        tenant = make_tenant(db)
        integration = WialonIntegration(
            tenant_id=tenant.id,
            name="pagination",
            base_url="https://synthetic.invalid",
            secret_ref="TEST_TOKEN",
            webhook_secret_ref="TEST_WEBHOOK",
        )
        db.add(integration)
        db.flush()
        fake = FakeWialonClient()
        fake._data["avl_unit"] = [
            {"_synthetic": True, "id": i, "nm": f"Synthetic {i}"} for i in range(105)
        ]
        responses: list[dict[str, object]] = []
        discovery(db, integration, fake, responses.append)
        assert db.scalar(select(func.count()).select_from(Unit)) == 105
        assert len(responses) == 3
    engine.dispose()
