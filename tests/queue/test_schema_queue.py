"""Contrato §4 y nombres espanoles contra el catalogo PostgreSQL real."""

import re
import uuid

import pytest
from sqlalchemy import DateTime, Engine, inspect, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from lockus.db.models.queue import InboxEvent, OutboxEvent
from tests.support.factories import make_tenant
from tests.support.schema_glossary import schema_columns


@pytest.mark.parametrize(
    "old,model", [("inbox_events", InboxEvent), ("outbox_events", OutboxEvent)]
)
def test_queue_columns_defaults_indexes_and_tenant_constraints(queue_engine: Engine, old, model):
    table, columns = schema_columns(old)
    inspector = inspect(queue_engine)
    actual = {item["name"]: item for item in inspector.get_columns(table)}
    assert set(actual) == set(columns.values())
    for attribute in model.__mapper__.column_attrs:
        assert attribute.columns[0].name == columns[attribute.key]
    for column in actual.values():
        if isinstance(column["type"], DateTime):
            assert column["type"].timezone
    assert actual["id"]["default"] == "uuidv7()"
    assert actual["intentos"]["default"] == "0"
    assert "pending" in actual["estado"]["default"]
    assert {tuple(item["column_names"]) for item in inspector.get_unique_constraints(table)} == {
        ("id_organizacion", "id"),
        ("id_organizacion", "clave_deduplicacion"),
    }
    assert inspector.get_foreign_keys(table)[0]["referred_table"] == "organizaciones"
    # FK futuras (integracion, test_run) quedan como uuid sin tablas anticipadas.
    assert len(inspector.get_foreign_keys(table)) == 1
    status_check = next(
        item
        for item in inspector.get_check_constraints(table)
        if item["name"] == f"com_{table}_estado"
    )
    assert set(re.findall(r"'([^']+)'", status_check["sqltext"])) == {
        "pending",
        "processing",
        "failed",
        "dead",
        "ignored",
        "processed" if model is InboxEvent else "done",
    }
    with queue_engine.connect() as connection:
        definition = connection.scalar(
            text("SELECT indexdef FROM pg_indexes WHERE indexname=:name"),
            {"name": f"idx_{table}_reclamo"},
        )
        assert "(disponible_en)" in definition
        assert "pending" in definition and "processing" in definition and "WHERE" in definition


@pytest.mark.parametrize(
    "model,fields",
    [
        (InboxEvent, {"source": "wialon"}),
        (OutboxEvent, {"kind": "notify_admin"}),
    ],
)
@pytest.mark.parametrize("invalid", ["tenant", "status", "type"])
def test_queue_rejects_orphan_tenant_unknown_status_and_type(
    queue_engine: Engine, model, fields, invalid
):
    with Session(queue_engine) as session:
        tenant = make_tenant(session)
        params = dict(tenant_id=tenant.id, dedupe_key="invalid", payload={}, **fields)
        if invalid == "tenant":
            params["tenant_id"] = uuid.uuid7()
        elif invalid == "status":
            params["status"] = "unknown"
        else:
            params[next(iter(fields))] = "unknown"
        session.add(model(**params))
        with pytest.raises(IntegrityError) as error:
            session.flush()
        assert error.value.orig.sqlstate == ("23503" if invalid == "tenant" else "23514")
