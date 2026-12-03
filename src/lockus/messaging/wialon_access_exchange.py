"""Redeem a one-time Wialon login and open a scoped WhatsApp session."""

import json
from collections.abc import Callable
from contextlib import suppress
from datetime import UTC, datetime, timedelta
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from lockus.core.config import get_settings
from lockus.db.models.core import AuditLog
from lockus.db.models.customers import ConsentRecord, Contact, CustomerContact
from lockus.db.models.whatsapp_access import WhatsAppAccessState
from lockus.db.models.wialon_access import WialonAccessLink, WialonUser
from lockus.db.session import session_scope
from lockus.domain.wialon_users import allowed_units, resolve_customer
from lockus.integrations.wialon.user_inventory import (
    UserInventory,
    UserTokenClient,
    read_user_inventory,
)
from lockus.messaging.access_menu import after_login_text
from lockus.messaging.access_replies import reply
from lockus.messaging.access_sessions import start_session
from lockus.messaging.wialon_access_links import consume_link
from lockus.queue.pubsub import get_publisher
from lockus.security.rbac import TenantContext


def _open_session(
    db: Session,
    state: WhatsAppAccessState,
    link_id: UUID,
    option_key: str | None,
    inventory: UserInventory,
    now: datetime,
) -> bool:
    tenant_id = state.tenant_id
    context = TenantContext(tenant_id)
    db.execute(
        insert(WialonUser)
        .values(
            tenant_id=tenant_id,
            external_id=inventory.external_id,
            name=inventory.name,
            account_external_id=inventory.account_external_id,
        )
        .on_conflict_do_nothing(index_elements=[WialonUser.tenant_id, WialonUser.external_id])
    )
    customer_id = resolve_customer(
        db, context, inventory.external_id, inventory.name, inventory.account_external_id, now
    )
    if customer_id is None or not allowed_units(
        db, context, customer_id, inventory.visible_units, now
    ):
        return False
    user_id = db.scalar(
        select(WialonUser.id).where(
            WialonUser.tenant_id == tenant_id, WialonUser.external_id == inventory.external_id
        )
    )
    assert user_id is not None
    db.execute(
        insert(Contact)
        .values(tenant_id=tenant_id, phone_e164=state.phone_e164, full_name=inventory.name)
        .on_conflict_do_nothing(index_elements=[Contact.tenant_id, Contact.phone_e164])
    )
    contact = db.scalar(
        select(Contact)
        .where(Contact.tenant_id == tenant_id, Contact.phone_e164 == state.phone_e164)
        .with_for_update()
    )
    assert contact is not None
    if contact.status != "active":
        return False
    db.execute(
        insert(CustomerContact)
        .values(tenant_id=tenant_id, customer_id=customer_id, contact_id=contact.id)
        .on_conflict_do_nothing()
    )
    db.add(
        ConsentRecord(
            tenant_id=tenant_id,
            contact_id=contact.id,
            decision="opt_in",
            source="wialon_login",
            evidence=json.dumps(
                {"wialon_user_id": inventory.external_id, "access_link_id": str(link_id)}
            ),
            occurred_at=now,
        )
    )
    start_session(
        db,
        contact,
        state.phone_e164,
        now,
        wialon_user_id=user_id,
        customer_id=customer_id,
        visible_wialon_units=sorted(inventory.visible_units),
    )
    reply(
        db,
        state,
        "wialon_success",
        now,
        name=inventory.name,
        after_login=after_login_text(option_key or state.selected_option or "flotilla"),
    )
    state.attempts = 0
    state.candidate_username = None
    state.selected_option = None
    state.expires_at = now
    return True


def exchange(
    nonce: str, auth_hash: str | None, client_factory: Callable[[], UserTokenClient]
) -> bool:
    used_at = datetime.now(UTC)
    with session_scope() as db:
        link = consume_link(db, nonce, used_at)
        if link is None:
            return False
        link_id, tenant_id, state_id = link.id, link.tenant_id, link.access_state_id
        option_key = link.selected_option

    inventory = None
    if auth_hash:
        with suppress(Exception):
            inventory = read_user_inventory(client_factory(), auth_hash, use_auth_hash=True)
    with session_scope() as db:
        state = db.scalar(
            select(WhatsAppAccessState)
            .where(WhatsAppAccessState.tenant_id == tenant_id, WhatsAppAccessState.id == state_id)
            .with_for_update()
        )
        claim = db.scalar(
            select(WialonAccessLink.used_at).where(
                WialonAccessLink.tenant_id == tenant_id, WialonAccessLink.id == link_id
            )
        )
        if state is None or claim != used_at:
            return False
        now = datetime.now(UTC)
        success = (
            inventory is not None
            and now - timedelta(hours=24) < state.last_message_at <= now
            and _open_session(db, state, link_id, option_key, inventory, now)
        )
        if not success:
            reply(db, state, "wialon_failure", now)
        db.add(
            AuditLog(
                tenant_id=tenant_id,
                action="wialon_access.resolved" if success else "wialon_access.rejected",
                entity_type="wialon_access_link",
                entity_id=str(link_id),
                detail={},
            )
        )
    with suppress(Exception):
        get_publisher().publish(get_settings().PUBSUB_TOPIC_OUTBOUND, str(link_id).encode(), {})
    return success
