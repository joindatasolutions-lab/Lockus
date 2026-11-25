"""Read-only transaction, independent audit, denial and structured notices."""

import pytest
from sqlalchemy import select, text
from sqlalchemy.exc import DBAPIError

from lockus.ai.tools import execute_tool
from lockus.db.base import Base
from lockus.db.models.ai import AIToolExecution
from lockus.domain.hardware.search import NO_MATCH_NOTICE, search_hardware
from tests.hardware.conftest import hardware

pytestmark = pytest.mark.db


def test_hardware_no_match_is_not_error_or_incompatibility(hardware_world):
    db, tenant, contact, run = hardware_world
    result = execute_tool(tenant.id, contact.id, run.id, "buscar_hardware", {"query": "ABSENT"})
    assert result == {"items": [], "total": 0, "aviso": NO_MATCH_NOTICE}
    assert "error" not in result
    assert "eso NO significa que sea incompatible" in result["aviso"]
    audit = db.scalar(select(AIToolExecution))
    assert audit.tool_name == "buscar_hardware" and audit.authorized
    assert audit.result_summary == "results:0"


def test_hardware_pending_review_and_manufacturer_total_without_unit_access(
    hardware_world, monkeypatch
):
    db, tenant, contact, run = hardware_world
    db.add_all([hardware(f"MODEL{index}") for index in range(4)])
    db.commit()

    def forbidden(*args):
        raise AssertionError("Global catalog must not request unit authorization")

    monkeypatch.setattr("lockus.ai.tools.authorize_unit_access", forbidden)
    result = execute_tool(tenant.id, contact.id, run.id, "buscar_hardware", {"query": "Teltonika"})
    assert result["total"] == 4 and len(result["items"]) == 3
    assert "pendientes de revisión" in result["aviso"]
    for item in result["items"]:
        assert item["estado_revision"] == "pendiente_revision"
        assert item["verificado_en"] == "2026-11-24"


@pytest.mark.parametrize("query", [None, 123, [], "", "   ", "x" * 301])
def test_hardware_invalid_tool_query_audited(hardware_world, query):
    db, tenant, contact, run = hardware_world
    result = execute_tool(tenant.id, contact.id, run.id, "buscar_hardware", {"query": query})
    assert result == {"error": "invalid_hardware_query"}
    audit = db.scalar(select(AIToolExecution))
    assert not audit.authorized and audit.result_summary == "invalid_hardware_query"


def test_hardware_execute_false_does_not_search_and_is_audited(hardware_world, monkeypatch):
    db, tenant, contact, run = hardware_world

    def forbidden(*args):
        raise AssertionError("Denied tool must not search")

    monkeypatch.setattr("lockus.ai.hardware_tool.search_hardware", forbidden)
    result = execute_tool(
        tenant.id, contact.id, run.id, "buscar_hardware", {"query": "FMB920"}, execute=False
    )
    assert result == {"error": "not_authorized"}
    audit = db.scalar(select(AIToolExecution))
    assert not audit.authorized and audit.result_summary == "not_authorized"


@pytest.mark.parametrize("attempt_write", [False, True])
def test_hardware_readonly_audit_survives_rollback_no_business_writes(
    hardware_world, monkeypatch, attempt_write
):
    db, tenant, contact, run = hardware_world
    db.add(hardware())
    db.commit()
    tables = [
        table
        for table in Base.metadata.sorted_tables
        if table.name != AIToolExecution.__tablename__
    ]

    def snapshot():
        return {
            table.name: db.execute(select(table).order_by(*table.primary_key.columns)).all()
            for table in tables
        }

    before = snapshot()
    db.commit()
    observed = []

    def inspect(session, query):
        observed.append(session.scalar(text("SHOW transaction_read_only")))
        if attempt_write:
            session.execute(text("UPDATE catalogo_hardware SET activo = false"))
        return search_hardware(session, query)

    monkeypatch.setattr("lockus.ai.hardware_tool.search_hardware", inspect)
    if attempt_write:
        with pytest.raises(DBAPIError):
            execute_tool(tenant.id, contact.id, run.id, "buscar_hardware", {"query": "FMB920"})
    else:
        assert execute_tool(tenant.id, contact.id, run.id, "buscar_hardware", {"query": "FMB920"})[
            "items"
        ]
    assert observed == ["on"]
    assert snapshot() == before
    audits = db.scalars(select(AIToolExecution)).all()
    assert len(audits) == 1
    audit = audits[0]
    assert audit.authorized is (not attempt_write)
    assert audit.tool_name == "buscar_hardware" and audit.duration_ms >= 0
    assert audit.args == {"query": "FMB920"}
