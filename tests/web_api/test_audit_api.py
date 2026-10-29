import pytest
from sqlalchemy.orm import Session

from lockus.db.engine import get_engine
from lockus.db.models.core import AuditLog
from lockus.services.platform_api import app
from tests.support.client import login_as, make_client
from tests.support.factories import make_tenant, make_user


@pytest.mark.db
@pytest.mark.asyncio
async def test_audit_tenant_scope_and_pagination(clean_db: str) -> None:
    with Session(get_engine(), expire_on_commit=False) as db:
        tenant, other = make_tenant(db), make_tenant(db)
        admin = make_user(db, tenant, role="admin")
        viewer = make_user(db, tenant, role="viewer")
        db.add_all(
            [
                AuditLog(tenant_id=tenant.id, action="synthetic.one"),
                AuditLog(tenant_id=tenant.id, action="synthetic.two"),
                AuditLog(tenant_id=other.id, action="synthetic.secret"),
            ]
        )
        db.commit()
    async with make_client(app) as client:
        await login_as(client, admin)
        first = await client.get("/api/v1/audit-log?limit=1")
        assert first.status_code == 200 and first.json()["next_cursor"]
        second = await client.get(
            "/api/v1/audit-log", params={"limit": 1, "cursor": first.json()["next_cursor"]}
        )
        assert second.status_code == 200
        assert first.json()["items"][0]["id"] != second.json()["items"][0]["id"]
        all_rows = (await client.get("/api/v1/audit-log?limit=200")).json()["items"]
        assert "synthetic.secret" not in [row["action"] for row in all_rows]
    async with make_client(app) as client:
        await login_as(client, viewer)
        assert (await client.get("/api/v1/audit-log")).status_code == 403
