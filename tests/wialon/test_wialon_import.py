"""Importación por CLI con inventario sintético y PostgreSQL local."""

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from lockus.cli import main
from lockus.db.models.core import AuditLog
from lockus.db.models.customers import Customer
from lockus.db.models.wialon import Unit, WialonAccount, WialonIntegration, WialonResource
from lockus.integrations.wialon.fake import FakeWialonClient
from tests.clients.conftest import app, db  # noqa: F401
from tests.support.factories import make_tenant

SYNTHETIC_TOKEN = "token-sintético-de-prueba"


@pytest.fixture
def inventory(db: Session, monkeypatch: pytest.MonkeyPatch) -> WialonIntegration:  # noqa: F811
    tenant = make_tenant(db)
    integration = WialonIntegration(
        tenant_id=tenant.id,
        name="Inventario sintético",
        base_url="https://synthetic.invalid",
        secret_ref="WIALON_TOKEN_MAIN",
        webhook_secret_ref="TEST_WEBHOOK",
    )
    db.add(integration)
    db.commit()
    monkeypatch.setenv("WIALON_TOKEN_MAIN", SYNTHETIC_TOKEN)
    return integration


@pytest.mark.parametrize("account_first", [True, False])
def test_import_is_idempotent(
    db: Session,  # noqa: F811
    inventory: WialonIntegration,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    account_first: bool,
) -> None:
    fake = FakeWialonClient()
    resources = [
        {"id": 1, "bact": 1, "nm": "Cuenta principal", "token": SYNTHETIC_TOKEN},
        {"id": 20, "bact": 1, "nm": "Recurso secundario"},
    ]
    if not account_first:
        resources.reverse()
    fake._data["avl_resource"] = [
        *resources,
        {"id": 3, "bact": 3, "nm": "Duplicado"},
        {"id": 4, "bact": 4, "nm": "Nombre de Wialon"},
        {"id": 5, "bact": 5},
    ]
    fake._data["avl_unit"].extend(
        [
            {"id": 6, "nm": "Cuenta no visible", "bact": 99, "resource_id": 1},
            {"id": 7, "nm": "Recurso de respaldo", "resource_id": 4},
        ]
    )
    monkeypatch.setattr("lockus.commands.wialon_import.FakeWialonClient", lambda: fake)
    duplicate = Customer(tenant_id=inventory.tenant_id, name="DUPLICADO", status="active")
    manual = Customer(tenant_id=inventory.tenant_id, name="Cliente manual", status="active")
    db.add_all([duplicate, manual])
    db.flush()
    db.add(
        WialonAccount(
            tenant_id=inventory.tenant_id,
            integration_id=inventory.id,
            external_id="4",
            customer_id=manual.id,
            status="confirmed",
        )
    )
    db.commit()

    argv = ["wialon-import", "--integration", str(inventory.id), "--create-customers"]
    assert main(argv) == 0
    first = capsys.readouterr()
    assert "Cuentas antes/después: 1/4" in first.out
    assert "Unidades antes/después: 0/3" in first.out
    assert "Unidades ligadas a una cuenta: 2" in first.out
    assert "Unidades de cuentas no visibles: 1" in first.out
    assert "Clientes creados: 2" in first.out
    assert "Clientes reutilizados: 1" in first.out
    assert "Cuentas ya vinculadas: 1" in first.out
    assert SYNTHETIC_TOKEN not in first.out + first.err
    assert "WIALON_TOKEN_MAIN" not in first.out + first.err
    assert main(argv) == 0
    second = capsys.readouterr()
    assert "Cuentas antes/después: 4/4" in second.out
    assert "Unidades antes/después: 3/3" in second.out
    assert "Unidades ligadas a una cuenta: 2" in second.out
    assert "Unidades de cuentas no visibles: 1" in second.out
    assert "Clientes creados: 0" in second.out
    assert "Clientes reutilizados: 0" in second.out
    assert "Cuentas ya vinculadas: 4" in second.out

    accounts = {account.external_id: account for account in db.scalars(select(WialonAccount))}
    customers = {customer.id: customer for customer in db.scalars(select(Customer))}
    assert len(customers) == 4
    assert accounts["1"].name == customers[accounts["1"].customer_id].name == "Cuenta principal"
    assert customers[accounts["1"].customer_id].status == "active"
    assert accounts["3"].customer_id == duplicate.id
    assert accounts["4"].customer_id == manual.id
    assert accounts["4"].status == "confirmed"
    assert customers[accounts["5"].customer_id].name == "Cuenta Wialon 5"
    units = {unit.external_id: unit for unit in db.scalars(select(Unit))}
    resources_by_id = {resource.id: resource for resource in db.scalars(select(WialonResource))}
    primary = resources_by_id[units["2"].resource_id]
    assert primary.external_id == "1"
    assert primary.account_id == accounts["1"].id
    assert units["6"].resource_id is None
    assert resources_by_id[units["7"].resource_id].account_id == accounts["4"].id
    assert all(unit.last_synced_at is not None for unit in units.values())
    audits = db.scalars(select(AuditLog)).all()
    expected_accounts = [accounts[key] for key in ("1", "3", "5")]
    assert {audit.entity_id: audit.detail for audit in audits} == {
        str(account.id): {"customer_id": str(account.customer_id), "origen": "importacion"}
        for account in expected_accounts
    }
    assert len(audits) == len(expected_accounts)
    assert all(audit.action == "wialon_access.customer_provisioned" for audit in audits)


def test_dry_run_rolls_back_inventory_and_audit(
    db: Session,  # noqa: F811
    inventory: WialonIntegration,
    capsys: pytest.CaptureFixture[str],
) -> None:
    argv = ["wialon-import", "--integration", str(inventory.id)]
    assert main([*argv, "--create-customers", "--dry-run"]) == 0
    result = capsys.readouterr()
    assert "Simulación: transacción revertida." in result.out
    assert "Cuentas antes/después: 0/1" in result.out
    assert "Unidades antes/después: 0/1" in result.out
    assert "Clientes creados: 1" in result.out
    for model in (WialonAccount, Unit, Customer, AuditLog):
        assert db.scalar(select(model)) is None
    db.refresh(inventory)
    assert inventory.last_synced_at is None

    assert main(argv) == 0
    assert db.scalar(select(WialonAccount.customer_id)) is None
    assert db.scalar(select(Unit.last_synced_at)) is not None
    assert db.scalar(select(Customer)) is None
