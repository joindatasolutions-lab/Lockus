"""Discover synthetic or live Wialon inventory without mutating Wialon."""

from collections.abc import Callable
from datetime import UTC, datetime
from typing import cast

from sqlalchemy import select
from sqlalchemy.orm import Session

from lockus.db.models.wialon import Unit, WialonAccount, WialonIntegration, WialonResource
from lockus.integrations.wialon.client import WialonClient
from lockus.integrations.wialon.redact import redact


def discovery(
    session: Session,
    integration: WialonIntegration,
    client: WialonClient,
    capture: Callable[[dict[str, object]], None] | None = None,
) -> None:
    pages: list[tuple[str, dict[str, object]]] = []
    for item_type in ("avl_resource", "avl_unit"):
        start = 0
        while True:
            response = client.request(
                "core/search_items",
                {
                    "spec": {
                        "itemsType": item_type,
                        "propName": "sys_name",
                        "propValueMask": "*",
                        "sortType": "sys_name",
                    },
                    "force": 1,
                    "flags": 1,
                    "from": start,
                    "to": start + 99,
                },
            )
            items = response.get("items", [])
            if not isinstance(items, list):
                raise ValueError("Invalid Wialon items")
            pages.append((item_type, response))
            start += len(items)
            total = response.get("totalItemsCount")
            if not items or (isinstance(total, int) and start >= total):
                break
            if total is None and len(items) < 100:
                break
    locked_id = session.scalar(
        select(WialonIntegration.id)
        .where(
            WialonIntegration.id == integration.id,
            WialonIntegration.tenant_id == integration.tenant_id,
        )
        .with_for_update()
    )
    if locked_id is None:
        raise ValueError("Integration not found")
    now = datetime.now(UTC)
    for item_type, response in pages:
        if capture is not None:
            capture(response)
        items = response.get("items", [])
        assert isinstance(items, list)
        for item in items:
            if not isinstance(item, dict) or "id" not in item:
                raise ValueError("Invalid Wialon item")
            raw = cast(dict[str, object], redact(item))
            external_id = str(item["id"])
            name = str(item.get("nm", external_id))
            if item_type == "avl_resource":
                row = session.scalar(
                    select(WialonResource).where(
                        WialonResource.integration_id == integration.id,
                        WialonResource.external_id == external_id,
                    )
                )
                if row is None:
                    row = WialonResource(
                        tenant_id=integration.tenant_id,
                        integration_id=integration.id,
                        external_id=external_id,
                    )
                    session.add(row)
                row.name, row.raw, row.last_seen_at = name, raw, now
                account_id = item.get("account_id")
                if account_id is not None:
                    account = session.scalar(
                        select(WialonAccount).where(
                            WialonAccount.integration_id == integration.id,
                            WialonAccount.external_id == str(account_id),
                        )
                    )
                    if account is None:
                        account = WialonAccount(
                            tenant_id=integration.tenant_id,
                            integration_id=integration.id,
                            external_id=str(account_id),
                            status="observed",
                        )
                        session.add(account)
                    account.name, account.raw, account.last_seen_at = name, raw, now
                    session.flush()
                    row.account_id = account.id
            else:
                unit = session.scalar(
                    select(Unit).where(
                        Unit.integration_id == integration.id, Unit.external_id == external_id
                    )
                )
                if unit is None:
                    unit = Unit(
                        tenant_id=integration.tenant_id,
                        integration_id=integration.id,
                        external_id=external_id,
                    )
                    session.add(unit)
                unit.name, unit.raw, unit.last_seen_at = name, raw, now
                resource_id = item.get("resource_id")
                if resource_id is not None:
                    resource = session.scalar(
                        select(WialonResource).where(
                            WialonResource.integration_id == integration.id,
                            WialonResource.external_id == str(resource_id),
                        )
                    )
                    if resource is not None:
                        unit.resource_id = resource.id
        session.flush()
