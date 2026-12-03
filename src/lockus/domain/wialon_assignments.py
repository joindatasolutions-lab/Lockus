"""Alinea las asignaciones vigentes con las cuentas visibles en Wialon."""

from datetime import UTC, datetime

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from lockus.db.models.core import AuditLog
from lockus.db.models.customers import UnitCustomerAssignment
from lockus.db.models.wialon import Unit, WialonAccount, WialonIntegration, WialonResource
from lockus.domain.clients import assignments
from lockus.domain.clients.schemas import AssignmentCreate
from lockus.security.rbac import TenantContext


def _audit(db: Session, row: UnitCustomerAssignment, action: str) -> None:
    db.add(
        AuditLog(
            tenant_id=row.tenant_id,
            action=action,
            entity_type="unit_assignment",
            entity_id=str(row.id),
            detail={
                "unit_id": str(row.unit_id),
                "customer_id": str(row.customer_id),
                "origen": "importacion",
            },
        )
    )


def reconcile_assignments(
    db: Session, integration: WialonIntegration, visible_account_units: set[str]
) -> tuple[int, int, int]:
    """Devuelve las altas, reasignaciones y asignaciones sin cambio."""
    context = TenantContext(integration.tenant_id)
    units = db.execute(
        select(Unit.id, WialonAccount.customer_id)
        .join(
            WialonResource,
            (WialonResource.tenant_id == Unit.tenant_id)
            & (WialonResource.integration_id == Unit.integration_id)
            & (WialonResource.id == Unit.resource_id),
        )
        .join(
            WialonAccount,
            (WialonAccount.tenant_id == WialonResource.tenant_id)
            & (WialonAccount.integration_id == WialonResource.integration_id)
            & (WialonAccount.id == WialonResource.account_id),
        )
        .where(
            Unit.tenant_id == context.tenant_id,
            Unit.integration_id == integration.id,
            Unit.external_id.in_(visible_account_units),
            WialonAccount.customer_id.is_not(None),
        )
        .order_by(Unit.id)
        .with_for_update(of=Unit)
    ).all()
    now = datetime.now(UTC)
    created = reassigned = unchanged = 0
    model = UnitCustomerAssignment
    for unit_id, customer_id in units:
        assert customer_id is not None
        current = db.scalar(
            select(model).where(
                model.tenant_id == context.tenant_id,
                model.unit_id == unit_id,
                model.valid_from <= now,
                or_(model.valid_to.is_(None), model.valid_to > now),
            )
        )
        if current is not None and current.customer_id == customer_id:
            unchanged += 1
            continue
        if current is None:
            created += 1
        else:
            assignments.end_assignment(db, current, now)
            _audit(db, current, "unit_assignment.closed")
            reassigned += 1
        row = assignments.create(
            db, context, unit_id, None, AssignmentCreate(customer_id=customer_id, valid_from=now)
        )
        _audit(db, row, "unit_assignment.created")
    return created, reassigned, unchanged
