"""Contrato de las diez tablas, FK compuestas e indices en PostgreSQL real."""

from pathlib import Path

import psycopg
import pytest
from sqlalchemy import inspect

from lockus.db.models.customers import (
    ConsentRecord,
    Contact,
    Customer,
    CustomerContact,
    UnitAccessGrant,
    UnitCustomerAssignment,
)
from lockus.db.models.wialon import Unit, WialonAccount, WialonIntegration, WialonResource
from tests.support.schema_glossary import schema_columns, schema_names

pytestmark = pytest.mark.db

MODELS = {
    "customers": Customer,
    "contacts": Contact,
    "customer_contacts": CustomerContact,
    "consent_records": ConsentRecord,
    "unit_access_grants": UnitAccessGrant,
    "wialon_integrations": WialonIntegration,
    "wialon_accounts": WialonAccount,
    "wialon_resources": WialonResource,
    "units": Unit,
    "unit_customer_assignments": UnitCustomerAssignment,
}


def test_clients_models_columns_constraints_and_indexes_match_glossary(db):
    inspector = inspect(db.get_bind())
    for old, model in MODELS.items():
        table, columns = schema_columns(old)
        assert model.__tablename__ == table
        assert {attr.key: attr.columns[0].name for attr in inspect(model).column_attrs} == columns
        assert {col["name"] for col in inspector.get_columns(table)} == set(columns.values())
        expected = {
            name.split(".")[1]
            for name in schema_names("restriccion").values()
            if name.startswith(table + ".")
        }
        assert {str(c.name) for c in model.__table__.constraints} == expected
        for fk in inspector.get_foreign_keys(table):
            if fk["referred_table"] not in {"organizaciones", "usuarios"}:
                assert fk["constrained_columns"][0] == "id_organizacion"
                assert fk["referred_columns"] == ["id_organizacion", "id"]


def test_clients_sql_indexes_exclude_and_secret_references(clean_db):
    with psycopg.connect(clean_db.replace("postgresql+psycopg://", "postgresql://")) as conn:
        indexes = dict(
            conn.execute("SELECT indexname,indexdef FROM pg_indexes WHERE schemaname='public'")
        )
        assert "lower(nombre)" in indexes["un_clientes_nombre"]
        assert "UNIQUE" in indexes["un_clientes_nombre"]
        assert "ocurrido_en DESC, id DESC" in indexes["idx_registros_consentimiento_contacto"]
        assert "WHERE (revocado_en IS NULL)" in indexes["un_permisos_acceso_unidades_vigentes"]
        exclusion = conn.execute(
            "SELECT pg_get_constraintdef(oid) FROM pg_constraint "
            "WHERE conname='com_asignaciones_unidades_sin_solapes'"
        ).fetchone()[0]
        for fragment in (
            "EXCLUDE USING gist",
            "id_organizacion WITH =",
            "id_unidad WITH =",
            "tstzrange(valido_desde, valido_hasta, '[)'::text) WITH &&",
        ):
            assert fragment in exclusion
        assert set(schema_columns("wialon_integrations")[1]) >= {"secret_ref", "webhook_secret_ref"}
        assert not set(schema_columns("wialon_integrations")[1]) & {
            "token",
            "access_token",
            "token_plaintext",
        }


def test_clients_layers_and_module_size():
    for root in (Path("src/lockus/domain/clients"), Path("src/lockus/api/v1")):
        for path in root.glob("*.py"):
            if root.name == "v1" and path.stem not in {
                "customers",
                "contacts",
                "consents",
                "units",
                "access_grants",
            }:
                continue
            source = path.read_text(encoding="utf-8")
            assert len(source.splitlines()) <= 300, path
            if root.name == "clients":
                assert "from fastapi" not in source and "import fastapi" not in source
            else:
                assert "from sqlalchemy" not in source and "from lockus.db.models" not in source
