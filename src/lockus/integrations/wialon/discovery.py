"""Discover synthetic or live Wialon inventory without mutating Wialon."""

from collections.abc import Callable
from datetime import UTC, datetime
from typing import cast

from sqlalchemy import select
from sqlalchemy.orm import Session

from lockus.db.models.wialon import Unit, WialonAccount, WialonIntegration, WialonResource
from lockus.integrations.wialon.client import WialonClient, search_pages
from lockus.integrations.wialon.redact import redact


def discovery(
    session: Session,
    integration: WialonIntegration,
    client: WialonClient,
    capture: Callable[[dict[str, object]], None] | None = None,
    *,
    visible_account_units: set[str] | None = None,
) -> tuple[int, int]:
    """Return the counts of units linked and units with an invisible account."""
    pages = [
        (item_type, response)
        for item_type in ("avl_resource", "avl_unit")
        for response in search_pages(client, item_type, 0x5)
    ]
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
    visible_resources: dict[str, WialonResource] = {}
    linked_units = invisible_account_units = 0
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
                visible_resources[external_id] = row
                account_id = item.get("bact")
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
                    account_name = item.get("nm")
                    if account_name and (external_id == str(account_id) or not account.name):
                        account.name = str(account_name)
                    account.raw, account.last_seen_at = raw, now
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
                account_id = item.get("bact")
                resource_id = item.get("resource_id")
                resource = None
                if account_id is not None:
                    resource = visible_resources.get(str(account_id))
                    if resource is None:
                        invisible_account_units += 1
                elif resource_id is not None:
                    resource = session.scalar(
                        select(WialonResource).where(
                            WialonResource.integration_id == integration.id,
                            WialonResource.external_id == str(resource_id),
                        )
                    )
                if resource is not None:
                    unit.resource_id = resource.id
                    linked_units += 1
                    if (
                        visible_account_units is not None
                        and resource.last_seen_at == now
                        and resource.raw.get("bact") is not None
                    ):
                        visible_account_units.add(external_id)
        session.flush()
    return linked_units, invisible_account_units
