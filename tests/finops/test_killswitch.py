import pytest
from sqlalchemy.orm import Session

from lockus.db.engine import get_engine
from lockus.db.models.core import SystemSetting
from lockus.finops.killswitch import kill_switch_active


@pytest.mark.db
def test_switch_requires_explicit_true(clean_db: str) -> None:
    with Session(get_engine()) as session:
        assert not kill_switch_active(session)
        switch = SystemSetting(key="kill_switch", value=True)
        session.add(switch)
        session.flush()
        assert kill_switch_active(session)
        switch.value = False
        session.flush()
        assert not kill_switch_active(session)


@pytest.mark.db
@pytest.mark.asyncio
async def test_push_leaves_outbox_untouched_when_paused(clean_db: str) -> None:
    from lockus.db.models.queue import OutboxEvent
    from lockus.messaging.worker import drain_outbox
    from lockus.queue.pubsub import get_publisher
    from lockus.services.app_factory import create_app
    from tests.support.client import make_client
    from tests.support.factories import make_tenant

    with Session(get_engine(), expire_on_commit=False) as session:
        tenant = make_tenant(session)
        row = OutboxEvent(tenant_id=tenant.id, kind="send_message", dedupe_key="pause", payload={})
        session.add_all([row, SystemSetting(key="kill_switch", value=True)])
        session.commit()
        row_id = row.id
    assert drain_outbox(get_publisher()) == {"paused": True}
    async with make_client(create_app("messaging-worker")) as client:
        response = await client.post(
            "/internal/pubsub/push",
            json={"message": {}},
            headers={"X-Internal-Token": "test-internal-token"},
        )
        assert response.status_code == 204
    with Session(get_engine()) as session:
        row = session.get(OutboxEvent, row_id)
        assert row is not None
        assert row.status == "pending"
        assert row.attempts == 0
        assert row.locked_until is None
