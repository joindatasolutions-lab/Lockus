"""Replay preserves inbox deduplication."""

import hashlib
import json
import subprocess
import sys

from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import Session

from lockus.core.config import child_env
from lockus.db.models.capture import TestRun as ReplayRun
from lockus.db.models.capture import WialonRawPayload
from lockus.db.models.queue import InboxEvent
from lockus.db.models.wialon import WialonIntegration
from lockus.integrations.wialon.replay import replay_raw_payloads
from tests.support.factories import make_tenant


def test_replay_is_idempotent(clean_db: str) -> None:
    engine = create_engine(clean_db)
    with Session(engine) as db:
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
        payloads = [
            WialonRawPayload(
                tenant_id=tenant.id,
                integration_id=integration.id,
                kind="discovery",
                sha256="synthetic",
                size_bytes=1,
                payload={"_synthetic": True},
            )
            for _ in range(2)
        ]
        db.add_all(payloads)
        db.flush()
        run = ReplayRun(tenant_id=tenant.id, kind="replay")
        for _ in range(2):
            replay_raw_payloads(db, integration.id, [p.id for p in payloads], run)
        assert db.scalar(select(func.count()).select_from(InboxEvent)) == 2
        assert db.scalar(select(func.count()).select_from(ReplayRun)) == 1
    engine.dispose()


def test_fake_spike_captures_redacted_payloads(clean_db: str) -> None:
    engine = create_engine(clean_db)
    with Session(engine) as db:
        tenant = make_tenant(db)
        integration = WialonIntegration(
            tenant_id=tenant.id,
            name="synthetic spike",
            base_url="https://synthetic.invalid",
            secret_ref="TEST_TOKEN",
            webhook_secret_ref="TEST_WEBHOOK",
        )
        db.add(integration)
        db.commit()
        identifier = str(integration.id)
    result = subprocess.run(
        [
            sys.executable,
            "-c",
            "from lockus.cli import main; raise SystemExit(main())",
            "wialon-spike",
            "--integration",
            identifier,
            "--fake",
        ],
        env=child_env({"ENVIRONMENT": "test", "DATABASE_URL": clean_db}),
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    with Session(engine) as db:
        rows = list(db.scalars(select(WialonRawPayload)))
        assert rows
        for row in rows:
            data = json.dumps(
                row.payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False
            ).encode("utf-8")
            assert row.sha256 == hashlib.sha256(data).hexdigest()
            assert row.size_bytes == len(data)
            assert "synthetic-session" not in data.decode()
    engine.dispose()
