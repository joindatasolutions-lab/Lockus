"""Resolve the customer attached to a verified Wialon identity."""

from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from lockus.db.models.core import AuditLog, Tenant
from lockus.db.models.customers import Customer
from lockus.db.models.wialon import WialonAccount, WialonIntegration
from lockus.db.models.wialon_access import WialonUser


class MissingWialonIntegration(Exception):
    pass


def resolve_customer(
    db: Session, user: WialonUser, account_name: str, base_url: str
) -> tuple[UUID, str]:
    if user.customer_id is not None:
        return user.customer_id, "usuario"
    tenant_id = user.tenant_id
    # Serialize provisioning even before an account row exists. NO KEY UPDATE
    # is compatible with the foreign-key checks of other exchanges.
    db.scalar(select(Tenant.id).where(Tenant.id == tenant_id).with_for_update(key_share=True))
    account = db.scalar(
        select(WialonAccount)
        .where(
            WialonAccount.tenant_id == tenant_id,
            WialonAccount.external_id == user.account_external_id,
        )
        .order_by(WialonAccount.customer_id.is_(None), WialonAccount.id)
        .limit(1)
        .with_for_update()
    )
    if account is None:
        integration_id = db.scalar(
            select(WialonIntegration.id)
            .where(WialonIntegration.tenant_id == tenant_id)
            .order_by(
                (func.rtrim(WialonIntegration.base_url, "/") == base_url.rstrip("/")).desc(),
                WialonIntegration.id,
            )
            .limit(1)
        )
        if integration_id is None:
            raise MissingWialonIntegration
        key = [WialonAccount.integration_id, WialonAccount.external_id]
        db.execute(
            insert(WialonAccount)
            .values(
                tenant_id=tenant_id,
                integration_id=integration_id,
                external_id=user.account_external_id,
                name=account_name,
            )
            .on_conflict_do_nothing(index_elements=key)
        )
        account = db.scalars(
            select(WialonAccount)
            .where(
                WialonAccount.tenant_id == tenant_id,
                WialonAccount.integration_id == integration_id,
                WialonAccount.external_id == user.account_external_id,
            )
            .with_for_update()
        ).one()
    if account.customer_id is not None:
        return account.customer_id, "cuenta"

    db.execute(
        insert(Customer)
        .values(tenant_id=tenant_id, name=account_name, status="active")
        .on_conflict_do_nothing(index_elements=[Customer.tenant_id, func.lower(Customer.name)])
    )
    customer_id = db.scalars(
        select(Customer.id).where(
            Customer.tenant_id == tenant_id, func.lower(Customer.name) == func.lower(account_name)
        )
    ).one()
    account.name = account_name
    account.customer_id = customer_id
    db.add(
        AuditLog(
            tenant_id=tenant_id,
            action="wialon_access.customer_provisioned",
            entity_type="wialon_account",
            entity_id=str(account.id),
            detail={"customer_id": str(customer_id)},
        )
    )
    return customer_id, "cuenta"
