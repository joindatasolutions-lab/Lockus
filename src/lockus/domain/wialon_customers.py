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


def lock_customer_provisioning(db: Session, tenant_id: UUID) -> None:
    # FOR NO KEY UPDATE serializes provisioning without blocking FK checks.
    db.scalar(select(Tenant.id).where(Tenant.id == tenant_id).with_for_update(key_share=True))


def resolve_customer(
    db: Session, user: WialonUser, account_name: str, base_url: str
) -> tuple[UUID, str]:
    if user.customer_id is not None:
        return user.customer_id, "usuario"
    tenant_id = user.tenant_id
    lock_customer_provisioning(db, tenant_id)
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
    customer_id, _ = provision_account_customer(db, account, account_name)
    return customer_id, "cuenta"


def provision_account_customer(
    db: Session, account: WialonAccount, name: str | None, *, origin: str | None = None
) -> tuple[UUID, bool]:
    """Vincula el cliente con la cuenta bajo los bloqueos de organización y cuenta."""
    if account.customer_id is not None:
        return account.customer_id, False

    tenant_id = account.tenant_id
    name = name if name and name.strip() else f"Cuenta Wialon {account.external_id}"
    customer_id = db.scalar(
        insert(Customer)
        .values(tenant_id=tenant_id, name=name, status="active")
        .on_conflict_do_nothing(index_elements=[Customer.tenant_id, func.lower(Customer.name)])
        .returning(Customer.id)
    )
    created = customer_id is not None
    if customer_id is None:
        customer_id = db.scalars(
            select(Customer.id).where(
                Customer.tenant_id == tenant_id, func.lower(Customer.name) == func.lower(name)
            )
        ).one()
    account.name = name
    account.customer_id = customer_id
    detail = {"customer_id": str(customer_id)}
    if origin is not None:
        detail["origen"] = origin
    db.add(
        AuditLog(
            tenant_id=tenant_id,
            action="wialon_access.customer_provisioned",
            entity_type="wialon_account",
            entity_id=str(account.id),
            detail=detail,
        )
    )
    return customer_id, created


def provision_integration_customers(
    db: Session, integration: WialonIntegration
) -> tuple[int, int, int]:
    """Devuelve los totales creados, reutilizados y previamente vinculados."""
    accounts = db.scalars(
        select(WialonAccount)
        .where(
            WialonAccount.tenant_id == integration.tenant_id,
            WialonAccount.integration_id == integration.id,
        )
        .order_by(WialonAccount.id)
        .with_for_update()
        .execution_options(populate_existing=True)
    ).all()
    created = reused = linked = 0
    for account in accounts:
        if account.customer_id is not None:
            linked += 1
            continue
        _, inserted = provision_account_customer(db, account, account.name, origin="importacion")
        if inserted:
            created += 1
        else:
            reused += 1
    return created, reused, linked
