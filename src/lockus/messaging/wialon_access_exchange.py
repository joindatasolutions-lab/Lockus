"""Redeem a Wialon challenge and resolve a customer's unit scope."""

from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from uuid import UUID

from lockus.db.models.core import AuditLog
from lockus.db.session import session_scope
from lockus.domain.wialon_users import allowed_units, resolve_customer
from lockus.integrations.wialon.user_inventory import UserTokenClient, read_user_inventory
from lockus.messaging.wialon_access_links import consume_link
from lockus.security.rbac import TenantContext


@dataclass(frozen=True)
class WialonAccessScope:
    tenant_id: UUID
    access_state_id: UUID
    customer_id: UUID
    user_id: str
    name: str
    units: frozenset[UUID]


def exchange(
    nonce: str, token: str, client_factory: Callable[[], UserTokenClient]
) -> WialonAccessScope | None:
    with session_scope() as db:
        link = consume_link(db, nonce, datetime.now(UTC))
        if link is None:
            return None
        link_id, tenant_id, state_id = link.id, link.tenant_id, link.access_state_id

    # The challenge has been consumed and committed before any provider request.
    inventory = read_user_inventory(client_factory(), token)
    with session_scope() as db:
        now = datetime.now(UTC)
        context = TenantContext(tenant_id)
        customer_id = (
            resolve_customer(
                db,
                context,
                inventory.external_id,
                inventory.name,
                inventory.account_external_id,
                now,
            )
            if inventory is not None
            else None
        )
        units = (
            allowed_units(db, context, customer_id, inventory.visible_units, now)
            if inventory is not None and customer_id is not None
            else frozenset()
        )
        scope = (
            WialonAccessScope(
                tenant_id, state_id, customer_id, inventory.external_id, inventory.name, units
            )
            if inventory is not None and customer_id is not None and units
            else None
        )
        db.add(
            AuditLog(
                tenant_id=tenant_id,
                action="wialon_access.resolved" if scope is not None else "wialon_access.rejected",
                entity_type="wialon_access_link",
                entity_id=str(link_id),
                detail={},
            )
        )
        return scope
