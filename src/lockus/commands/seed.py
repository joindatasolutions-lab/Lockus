"""Semilla local: valida el destino antes de abrir cualquier conexion."""

import argparse
from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.engine import make_url
from sqlalchemy.exc import ArgumentError, SQLAlchemyError
from sqlalchemy.orm import Session

from lockus.commands.seed_whatsapp import seed_whatsapp
from lockus.core.config import Settings
from lockus.core.problems import Problem
from lockus.db.engine import build_engine
from lockus.db.models.core import Tenant, User
from lockus.db.models.customers import Contact, Customer, CustomerContact, UnitCustomerAssignment
from lockus.db.models.events import MessageTemplate, NotificationRule
from lockus.db.models.finops import UsageEvent
from lockus.db.models.wialon import Unit, WialonIntegration
from lockus.security.passwords import hash_password


def safe_database(settings: Settings) -> bool:
    """Acepta solo PostgreSQL local TCP hacia una base de pruebas explicita."""
    if (
        "ENVIRONMENT" not in settings.model_fields_set
        or settings.ENVIRONMENT != "local"
        or not settings.DATABASE_URL.strip()
    ):
        return False
    try:
        url = make_url(settings.DATABASE_URL)
    except ArgumentError, ValueError, TypeError:
        return False
    return (
        url.drivername == "postgresql+psycopg"
        and url.host in {"127.0.0.1", "localhost", "::1"}
        and bool(url.database and url.database.endswith("_test"))
        and not url.query
    )


def register(subparsers: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    parser = subparsers.add_parser(
        "seed-dev", help="crea datos ficticios en una base local de prueba"
    )
    parser.add_argument("--reset", action="store_true", help="restablece las cuentas de ejemplo")
    parser.set_defaults(handler=run)


def run(args: argparse.Namespace) -> int:
    # Nunca cargar archivos dotenv, ni siquiera cuando ENVIRONMENT=local.
    settings = Settings(_env_file=None)
    if not safe_database(settings):
        print("seed-dev requiere ENVIRONMENT=local y una base local TCP terminada en _test.")
        return 1
    try:
        engine = build_engine(settings)
        try:
            with Session(engine) as db, db.begin():
                seed(db, settings.SEED_DEV_PASSWORD, reset=args.reset, settings=settings)
        finally:
            engine.dispose()
    except Problem, SQLAlchemyError, ValueError:
        print("No se pudo crear la semilla de desarrollo.")
        return 1
    print("Datos de desarrollo creados.")
    return 0


def seed(db: Session, password: str, *, reset: bool, settings: Settings | None = None) -> None:
    tenant = db.scalar(select(Tenant).where(Tenant.slug == "lockus"))
    if tenant is None:
        tenant = Tenant(slug="lockus", name="LOCKUS")
        db.add(tenant)
        db.flush()
    for role in ("super_admin", "admin", "operator", "viewer"):
        email = f"{'super' if role == 'super_admin' else role}@example.com"
        user = db.scalar(select(User).where(func.lower(User.email) == email))
        expected_tenant = None if role == "super_admin" else tenant.id
        if user is None:
            user = User(
                email=email,
                display_name=role,
                role=role,
                tenant_id=expected_tenant,
                password_hash=hash_password(password),
                must_change_password=False,
            )
            db.add(user)
        elif user.role != role or user.tenant_id != expected_tenant:
            raise ValueError("La cuenta de ejemplo pertenece a otro alcance")
        elif reset:
            user.password_hash = hash_password(password)
            user.password_encrypted = None
            user.is_active = True
            user.must_change_password = False
    customer = db.scalar(
        select(Customer).where(
            Customer.tenant_id == tenant.id, Customer.name == "Cliente de ejemplo"
        )
    )
    if customer is None:
        customer = Customer(tenant_id=tenant.id, name="Cliente de ejemplo")
        db.add(customer)
        db.flush()
    contact = db.scalar(
        select(Contact).where(
            Contact.tenant_id == tenant.id, Contact.phone_e164 == "+5215500000001"
        )
    )
    if contact is None:
        contact = Contact(
            tenant_id=tenant.id, full_name="Contacto de ejemplo", phone_e164="+5215500000001"
        )
        db.add(contact)
        db.flush()
    if db.get(CustomerContact, (tenant.id, customer.id, contact.id)) is None:
        db.add(CustomerContact(tenant_id=tenant.id, customer_id=customer.id, contact_id=contact.id))
    seed_whatsapp(db, contact, settings or Settings(_env_file=None), reset=reset)
    integration = db.scalar(
        select(WialonIntegration).where(
            WialonIntegration.tenant_id == tenant.id, WialonIntegration.name == "Ejemplo"
        )
    )
    if integration is None:
        integration = WialonIntegration(
            tenant_id=tenant.id,
            name="Ejemplo",
            base_url="https://example.com",
            secret_ref="WIALON_TOKEN_MAIN",
            webhook_secret_ref="WIALON_WEBHOOK_KEY_MAIN",
        )
        db.add(integration)
        db.flush()
    unit = db.scalar(
        select(Unit).where(Unit.integration_id == integration.id, Unit.external_id == "42")
    )
    if unit is None:
        unit = Unit(
            tenant_id=tenant.id,
            integration_id=integration.id,
            external_id="42",
            name="unit-42",
        )
        db.add(unit)
        db.flush()
        db.add(
            UnitCustomerAssignment(
                tenant_id=tenant.id,
                unit_id=unit.id,
                customer_id=customer.id,
                valid_from=datetime.now(UTC),
            )
        )
    template = db.scalar(
        select(MessageTemplate).where(
            MessageTemplate.tenant_id == tenant.id, MessageTemplate.name == "aviso_ejemplo"
        )
    )
    if template is None:
        template = MessageTemplate(
            tenant_id=tenant.id,
            name="aviso_ejemplo",
            meta_template_name="aviso_ejemplo",
            category="utility",
            status="approved",
            body_preview="Aviso de ejemplo",
        )
        db.add(template)
        db.flush()
    if (
        db.scalar(
            select(NotificationRule.id).where(
                NotificationRule.tenant_id == tenant.id, NotificationRule.name == "Regla de ejemplo"
            )
        )
        is None
    ):
        db.add(
            NotificationRule(
                tenant_id=tenant.id,
                customer_id=customer.id,
                name="Regla de ejemplo",
                event_type="speeding",
                template_id=template.id,
            )
        )
    source_id = UUID("00000000-0000-0000-0000-000000000015")
    if (
        db.scalar(
            select(UsageEvent.id).where(
                UsageEvent.source_type == "outbound_message", UsageEvent.source_id == source_id
            )
        )
        is None
    ):
        db.add(
            UsageEvent(
                tenant_id=tenant.id,
                customer_id=customer.id,
                occurred_at=datetime.now(UTC),
                kind="whatsapp_message",
                feature="test",
                category="utility",
                direction="outbound",
                cost_status="not_billable",
                source_type="outbound_message",
                source_id=source_id,
            )
        )
