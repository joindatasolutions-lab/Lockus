"""Tenant-scoped management of templates and notification rules."""

from uuid import UUID

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from lockus.core.problems import Problem
from lockus.db.models.customers import Customer, CustomerContact
from lockus.db.models.events import MessageTemplate, NotificationRule, RuleRecipient
from lockus.messaging.pagination import paginate
from lockus.messaging.schemas import RuleCreate, RulePatch, TemplateCreate, TemplatePatch


def rule_view(row: NotificationRule) -> dict[str, object]:
    return {
        key: getattr(row, key)
        for key in (
            "id",
            "customer_id",
            "name",
            "event_type",
            "template_id",
            "unit_ids",
            "param_bindings",
            "stale_after_seconds",
            "cooldown_seconds",
            "is_active",
            "created_at",
            "updated_at",
        )
    }


def template_view(row: MessageTemplate) -> dict[str, object]:
    return {
        key: getattr(row, key)
        for key in (
            "id",
            "name",
            "meta_template_name",
            "language",
            "category",
            "status",
            "body_preview",
            "param_names",
            "created_at",
            "updated_at",
        )
    }


def list_rules(db: Session, tenant: UUID, cursor: str | None, limit: int) -> dict[str, object]:
    rows, next_cursor = paginate(db, NotificationRule, tenant, cursor, limit)
    return {"items": [rule_view(row) for row in rows], "next_cursor": next_cursor}


def list_templates(db: Session, tenant: UUID, cursor: str | None, limit: int) -> dict[str, object]:
    rows, next_cursor = paginate(db, MessageTemplate, tenant, cursor, limit)
    return {"items": [template_view(row) for row in rows], "next_cursor": next_cursor}


def set_template_status(db: Session, row: MessageTemplate, status: str) -> MessageTemplate:
    row.status = status
    db.flush()
    return row


def template(db: Session, tenant: UUID, identifier: UUID) -> MessageTemplate:
    row = db.scalar(
        select(MessageTemplate).where(
            MessageTemplate.tenant_id == tenant, MessageTemplate.id == identifier
        )
    )
    if row is None:
        raise Problem(404, "not_found")
    return row


def rule(db: Session, tenant: UUID, identifier: UUID) -> NotificationRule:
    row = db.scalar(
        select(NotificationRule).where(
            NotificationRule.tenant_id == tenant, NotificationRule.id == identifier
        )
    )
    if row is None:
        raise Problem(404, "not_found")
    return row


def approved(db: Session, tenant: UUID, identifier: UUID) -> MessageTemplate:
    row = template(db, tenant, identifier)
    if row.status != "approved":
        raise Problem(422, "template_not_approved")
    return row


def validate_bindings(row: MessageTemplate, bindings: list[str]) -> None:
    allowed = {
        "unit.name",
        "event.type",
        "event.occurred_at",
        "event.address",
        "event.geofence",
        "event.speed_kmh",
        "customer.name",
    }
    if len(bindings) != len(row.param_names) or any(item not in allowed for item in bindings):
        raise Problem(422, "invalid_param_bindings")


def create_template(db: Session, tenant: UUID, data: TemplateCreate) -> MessageTemplate:
    row = MessageTemplate(tenant_id=tenant, **data.model_dump(), status="draft")
    db.add(row)
    db.flush()
    return row


def patch_template(db: Session, row: MessageTemplate, data: TemplatePatch) -> MessageTemplate:
    values = data.model_dump(exclude_unset=True)
    if any(value is None for value in values.values()):
        raise Problem(422, "validation_error")
    for key, value in values.items():
        setattr(row, key, value)
    if values:
        row.status = "draft"
    db.flush()
    return row


def create_rule(db: Session, tenant: UUID, user: UUID, data: RuleCreate) -> NotificationRule:
    selected = approved(db, tenant, data.template_id)
    validate_bindings(selected, data.param_bindings)
    if (
        db.scalar(
            select(Customer.id).where(Customer.tenant_id == tenant, Customer.id == data.customer_id)
        )
        is None
    ):
        raise Problem(404, "not_found")
    row = NotificationRule(
        tenant_id=tenant, created_by=user, **data.model_dump(exclude={"recipient_contact_ids"})
    )
    db.add(row)
    db.flush()
    replace_recipients(db, tenant, row, data.recipient_contact_ids)
    return row


def patch_rule(
    db: Session, tenant: UUID, row: NotificationRule, data: RulePatch
) -> NotificationRule:
    values = data.model_dump(exclude_unset=True)
    if any(value is None and key != "unit_ids" for key, value in values.items()):
        raise Problem(422, "validation_error")
    selected = approved(db, tenant, data.template_id or row.template_id)
    validate_bindings(
        selected, data.param_bindings if data.param_bindings is not None else row.param_bindings
    )
    for key, value in values.items():
        setattr(row, key, value)
    db.flush()
    return row


def replace_recipients(db: Session, tenant: UUID, row: NotificationRule, ids: list[UUID]) -> None:
    unique = set(ids)
    linked = set(
        db.scalars(
            select(CustomerContact.contact_id).where(
                CustomerContact.tenant_id == tenant,
                CustomerContact.customer_id == row.customer_id,
                CustomerContact.contact_id.in_(unique),
            )
        )
    )
    if linked != unique:
        raise Problem(422, "recipient_not_linked")
    db.execute(
        delete(RuleRecipient).where(
            RuleRecipient.tenant_id == tenant, RuleRecipient.rule_id == row.id
        )
    )
    db.add_all(
        [
            RuleRecipient(tenant_id=tenant, rule_id=row.id, contact_id=identifier)
            for identifier in unique
        ]
    )
    db.flush()
