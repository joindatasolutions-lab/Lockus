from datetime import UTC, datetime

import pytest
from sqlalchemy import text

from lockus.db.partitions import PARTITIONED_TABLES, _month, ensure_partitions
from lockus.services.ingress import app
from tests.support.client import make_client


@pytest.mark.db
@pytest.mark.asyncio
@pytest.mark.parametrize("table", PARTITIONED_TABLES)
async def test_missing_next_partition_is_not_ready(scenario, table):
    db, *_ = scenario
    month = _month(datetime.now(UTC).date(), 1)
    name = f"{table}_{month.year:04d}_{month.month:02d}"
    db.execute(text(f'DROP TABLE "{name}"'))
    db.commit()
    try:
        async with make_client(app) as client:
            response = await client.get("/readyz")
            assert response.status_code == 503
            assert response.json()["code"] == "partition_missing"
            ensure_partitions(db)
            db.commit()
            assert (await client.get("/readyz")).status_code == 200
    finally:
        ensure_partitions(db)
        db.commit()
