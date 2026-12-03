"""Evaluacion transaccional de reglas y consentimiento."""

import hashlib
import uuid
from datetime import UTC, datetime, timedelta

import structlog
from sqlalchemy import or_, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from lockus.db.models.capture import TestNumber
from lockus.db.models.customers import (
    ConsentRecord,
    Contact,
    Customer,
    CustomerContact,
    UnitCustomerAssignment,
)
from lockus.db.models.events import (
    GpsEvent,
    MessageTemplate,
    NotificationRule,
    OutboundMessage,
    RuleRecipient,
)
from lockus.db.models.queue import OutboxEvent
from lockus.db.models.wialon import Unit
from lockus.rules.render import render_parameters
from lockus.rules.stale import is_stale


def evaluate_rules(
    session: Session,
    event: GpsEvent,
    now: datetime | None = None,
    *,
    test_run_id: uuid.UUID | None = None,
) -> int:
    now = now or datetime.now(UTC)
    assignment = session.scalar(
        select(UnitCustomerAssignment).where(
            UnitCustomerAssignment.tenant_id == event.tenant_id,
            UnitCustomerAssignment.unit_id == event.unit_id,
            UnitCustomerAssignment.valid_from <= event.occurred_at,
            or_(
                UnitCustomerAssignment.valid_to.is_(None),
                UnitCustomerAssignment.valid_to > event.occurred_at,
            ),
        )
    )
    if assignment is None:
        return 0
    customer = session.scalar(
        select(Customer).where(
            Customer.tenant_id == event.tenant_id,
            Customer.id == assignment.customer_id,
            Customer.status == "active",
        )
    )
    unit = session.scalar(
        select(Unit).where(Unit.tenant_id == event.tenant_id, Unit.id == event.unit_id)
    )
    if customer is None or unit is None:
        return 0
    rules = session.scalars(
        select(NotificationRule)
        .where(
            NotificationRule.tenant_id == event.tenant_id,
            NotificationRule.customer_id == customer.id,
            NotificationRule.event_type == event.event_type,
            NotificationRule.is_active.is_(True),
        )
        .with_for_update()
    ).all()
    enqueued = 0
    for rule in rules:
        if rule.unit_ids is not None and event.unit_id not in rule.unit_ids:
            continue
        template = session.scalar(
            select(MessageTemplate).where(
                MessageTemplate.tenant_id == event.tenant_id, MessageTemplate.id == rule.template_id
            )
        )
        if template is None:
            continue
        contacts = session.scalars(
            select(Contact)
            .join(
                RuleRecipient,
                (RuleRecipient.tenant_id == Contact.tenant_id)
                & (RuleRecipient.contact_id == Contact.id),
            )
            .join(
                CustomerContact,
                (CustomerContact.tenant_id == Contact.tenant_id)
                & (CustomerContact.contact_id == Contact.id),
            )
            .where(
                Contact.tenant_id == event.tenant_id,
                Contact.status == "active",
                RuleRecipient.rule_id == rule.id,
                CustomerContact.customer_id == customer.id,
            )
        ).all()
        for contact in contacts:
            if (
                test_run_id is not None
                and session.scalar(
                    select(TestNumber.id).where(
                        TestNumber.tenant_id == event.tenant_id,
                        TestNumber.phone_e164 == contact.phone_e164,
                        TestNumber.is_active.is_(True),
                    )
                )
                is None
            ):
                continue
            consent = session.scalar(
                select(ConsentRecord.decision)
                .where(
                    ConsentRecord.tenant_id == event.tenant_id,
                    ConsentRecord.contact_id == contact.id,
                    ConsentRecord.occurred_at <= now,
                    ConsentRecord.source != "wialon_login",
                )
                .order_by(ConsentRecord.occurred_at.desc(), ConsentRecord.id.desc())
                .limit(1)
            )
            if consent != "opt_in":
                structlog.get_logger().info(
                    "rule.skipped_no_consent", rule_id=str(rule.id), contact_id=str(contact.id)
                )
                continue
            if rule.cooldown_seconds:
                recent = session.scalar(
                    select(OutboundMessage.id)
                    .join(
                        GpsEvent,
                        (GpsEvent.tenant_id == OutboundMessage.tenant_id)
                        & (GpsEvent.id == OutboundMessage.gps_event_id),
                    )
                    .where(
                        OutboundMessage.tenant_id == event.tenant_id,
                        OutboundMessage.rule_id == rule.id,
                        OutboundMessage.contact_id == contact.id,
                        GpsEvent.unit_id == event.unit_id,
                        OutboundMessage.created_at
                        >= now - timedelta(seconds=rule.cooldown_seconds),
                    )
                    .limit(1)
                )
                if recent is not None:
                    continue
            params = render_parameters(
                rule.param_bindings,
                unit_name=unit.name,
                event_type=event.event_type,
                occurred_at=event.occurred_at,
                address=event.address,
                geofence=event.geofence,
                speed_kmh=event.speed_kmh,
                customer_name=customer.name,
            )
            rendered = template.body_preview
            for index, value in enumerate(params, 1):
                rendered = rendered.replace("{{" + str(index) + "}}", value)
            stale = is_stale(event.occurred_at, now, rule.stale_after_seconds)
            message_id = uuid.uuid7()
            key = hashlib.sha256(f"{rule.id}:{contact.id}:{event.id}".encode()).hexdigest()
            outbox_id = session.scalar(
                insert(OutboxEvent)
                .values(
                    id=uuid.uuid7(),
                    tenant_id=event.tenant_id,
                    dedupe_key=key,
                    payload={"outbound_message_id": str(message_id)},
                    kind="send_message",
                    status="done" if stale else "pending",
                )
                .on_conflict_do_nothing(
                    index_elements=[OutboxEvent.tenant_id, OutboxEvent.dedupe_key]
                )
                .returning(OutboxEvent.id)
            )
            if outbox_id is None:
                continue
            session.add(
                OutboundMessage(
                    id=message_id,
                    tenant_id=event.tenant_id,
                    customer_id=customer.id,
                    contact_id=contact.id,
                    rule_id=rule.id,
                    template_id=template.id,
                    gps_event_id=event.id,
                    test_run_id=test_run_id,
                    kind="template",
                    category=template.category,
                    body_rendered=rendered,
                    params=params,
                    status="expired" if stale else "queued",
                    failure_code="stale" if stale else None,
                )
            )
            enqueued += int(not stale)
    return enqueued
