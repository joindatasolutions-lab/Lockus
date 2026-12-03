"""Importa el inventario de una integración Wialon."""

import argparse
import sys
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from lockus.core.config import get_settings
from lockus.db.engine import get_engine
from lockus.db.models.wialon import Unit, WialonAccount, WialonIntegration
from lockus.domain.wialon_assignments import reconcile_assignments
from lockus.domain.wialon_customers import (
    lock_customer_provisioning,
    provision_integration_customers,
)
from lockus.integrations.wialon.client import HttpWialonClient
from lockus.integrations.wialon.discovery import discovery
from lockus.integrations.wialon.fake import FakeWialonClient
from lockus.integrations.wialon.sync import sync_units


def register(subparsers: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    parser = subparsers.add_parser("wialon-import", help="importa cuentas y unidades de Wialon")
    parser.add_argument("--integration", required=True, type=UUID, help="UUID de la integración")
    parser.add_argument(
        "--create-customers", action="store_true", help="vincula clientes y asigna sus unidades"
    )
    parser.add_argument(
        "--dry-run", action="store_true", help="revierte la transacción al terminar"
    )
    parser.set_defaults(handler=run)


def _inventory_counts(db: Session, integration: WialonIntegration) -> tuple[int, int]:
    accounts, units = (
        db.scalar(
            select(func.count())
            .select_from(model)
            .where(model.tenant_id == integration.tenant_id, model.integration_id == integration.id)
        )
        or 0
        for model in (WialonAccount, Unit)
    )
    return accounts, units


def run(args: argparse.Namespace) -> int:
    try:
        with Session(get_engine()) as db:
            integration = db.get(WialonIntegration, args.integration)
            if integration is None:
                print("No se encontró la integración Wialon.", file=sys.stderr)
                return 1
            if args.create_customers:
                # El acceso por WhatsApp toma este bloqueo antes de bloquear cuentas.
                lock_customer_provisioning(db, integration.tenant_id)
            accounts_before, units_before = _inventory_counts(db, integration)
            client = (
                FakeWialonClient()
                if get_settings().WIALON_MODE == "fake"
                else HttpWialonClient(integration.base_url, integration.secret_ref)
            )
            visible_account_units: set[str] = set()
            try:
                linked_units, invisible_account_units = discovery(
                    db, integration, client, visible_account_units=visible_account_units
                )
            finally:
                client.close()
            sync_units(db, integration.id)
            created = reused = linked = 0
            assigned = reassigned = unchanged = 0
            if args.create_customers:
                created, reused, linked = provision_integration_customers(db, integration)
                assigned, reassigned, unchanged = reconcile_assignments(
                    db, integration, visible_account_units
                )
            accounts_after, units_after = _inventory_counts(db, integration)
            if args.dry_run:
                db.rollback()
            else:
                db.commit()
    except Exception:  # noqa: BLE001 - Las excepciones del proveedor pueden incluir credenciales.
        print("Falló la importación de Wialon.", file=sys.stderr)
        return 1

    if args.dry_run:
        print("Simulación: transacción revertida.")
    print(f"Cuentas antes/después: {accounts_before}/{accounts_after}")
    print(f"Unidades antes/después: {units_before}/{units_after}")
    print(f"Unidades ligadas a una cuenta: {linked_units}")
    print(f"Unidades de cuentas no visibles: {invisible_account_units}")
    print(f"Clientes creados: {created}")
    print(f"Clientes reutilizados: {reused}")
    print(f"Cuentas ya vinculadas: {linked}")
    print(f"Asignaciones creadas: {assigned}")
    print(f"Asignaciones reasignadas: {reassigned}")
    print(f"Asignaciones sin cambio: {unchanged}")
    return 0
