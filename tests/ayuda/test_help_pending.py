"""Synthetic knowledge-gap reports, CLI validation, privacy and database read-only mode."""

import json
from contextlib import contextmanager
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import select, text
from sqlalchemy.exc import DBAPIError, SQLAlchemyError

from lockus.cli import main
from lockus.db.base import Base
from lockus.db.models.ai import AIRun, AIToolExecution
from lockus.db.models.customers import Contact
from lockus.db.models.messaging import Conversation
from lockus.db.session import session_scope
from lockus.domain.ayuda.pending import pending_help
from tests.support.factories import make_tenant

pytestmark = pytest.mark.db


def _run(world, *, status="ok", when=None):
    db, tenant, _, conversation, _ = world
    row = AIRun(
        tenant_id=tenant.id,
        conversation_id=conversation.id,
        model="",
        status=status,
        created_at=when or datetime.now(UTC),
    )
    db.add(row)
    db.flush()
    return row


def _audit(world, query, *, tool="buscar_ayuda", summary="results:0", when=None, run=None):
    db, tenant, contact, _, _ = world
    run = run or _run(world)
    row = AIToolExecution(
        tenant_id=tenant.id,
        run_id=run.id,
        tool_name=tool,
        args={"query": query, "contact_id": str(contact.id), "phone": contact.phone_e164},
        authorized=True,
        result_summary=summary,
        duration_ms=1,
        created_at=when or datetime.now(UTC),
    )
    db.add(row)
    return row


def test_groups_normalizes_across_tenants_and_orders_by_count_then_latest(help_world):
    db, _, _, _, _ = help_world
    other = make_tenant(db)
    contact = Contact(tenant_id=other.id, full_name="Otro", phone_e164="+525555555552")
    db.add(contact)
    db.flush()
    conversation = Conversation(tenant_id=other.id, contact_id=contact.id)
    db.add(conversation)
    db.flush()
    other_world = db, other, contact, conversation, None
    now = datetime.now(UTC)
    query = "cómo configurar el equipo"
    _audit(help_world, "  CÓMO \t configurar\u00a0el \n equipo  ", when=now - timedelta(days=1))
    _audit(help_world, query, when=now - timedelta(hours=2))
    latest = now - timedelta(hours=1)
    _audit(other_world, query, when=latest)
    for _ in range(2):
        _audit(help_world, query, tool="buscar_hardware", when=now - timedelta(minutes=5))
    _audit(help_world, "anterior", when=now - timedelta(minutes=4))
    _audit(help_world, "reciente", when=now - timedelta(minutes=2))
    db.commit()

    rows = pending_help()["busquedas_sin_resultado"]
    assert [(r["consulta"], r["herramienta"], r["veces"]) for r in rows] == [
        (query, "buscar_ayuda", 3),
        (query, "buscar_hardware", 2),
        ("reciente", "buscar_ayuda", 1),
        ("anterior", "buscar_ayuda", 1),
    ]
    assert datetime.fromisoformat(rows[0]["ultima_vez"]) == latest


def test_only_empty_results_for_supported_tools_and_valid_queries_count(help_world):
    db, *_ = help_world
    _audit(help_world, "válida")
    for summary in ("results:1", "results:10", "results:00", "error", "not_authorized"):
        _audit(help_world, "no incluir", summary=summary)
    _audit(help_world, "otra herramienta", tool="list_my_units")
    for query in (None, 42, {"nested": "private"}, ["private"], "", " \t\n "):
        _audit(help_world, query)
    missing = _audit(help_world, "ausente")
    missing.args = {}
    db.commit()
    rows = pending_help()["busquedas_sin_resultado"]
    assert [(row["consulta"], row["veces"]) for row in rows] == [("válida", 1)]


def test_period_uses_tool_timestamp_and_excludes_future_rows(help_world):
    db, *_ = help_world
    now = datetime.now(UTC)
    _audit(help_world, "dentro", when=now - timedelta(days=6))
    _audit(help_world, "fuera", when=now - timedelta(days=8))
    _audit(help_world, "futuro", when=now + timedelta(days=1))
    db.commit()
    report = pending_help(days=7)
    assert report["periodo_dias"] == 7
    assert [row["consulta"] for row in report["busquedas_sin_resultado"]] == ["dentro"]
    assert pending_help(days=1)["busquedas_sin_resultado"] == []


def test_cli_defaults_and_explicit_limit_apply_after_grouping(help_world, capsys):
    db, *_ = help_world
    for index in range(51):
        _audit(help_world, f"consulta {index}")
    for query in (" PRINCIPAL ", "principal", "Principal"):
        _audit(help_world, query)
    db.commit()
    assert main(["ayuda-pendientes"]) == 0
    report = json.loads(capsys.readouterr().out)
    assert report["periodo_dias"] == 30
    assert len(report["busquedas_sin_resultado"]) == 50
    assert main(["ayuda-pendientes", "--dias", "365", "--limite", "1"]) == 0
    report = json.loads(capsys.readouterr().out)
    assert report["periodo_dias"] == 365
    assert len(report["busquedas_sin_resultado"]) == 1
    assert report["busquedas_sin_resultado"][0]["consulta"] == "principal"
    assert report["busquedas_sin_resultado"][0]["veces"] == 3


def test_handoffs_count_runs_in_period_without_double_counting_flag_or_audits(help_world):
    db, _, _, conversation, _ = help_world
    now = datetime.now(UTC)
    conversation.needs_human = True
    for _ in range(2):
        run = _run(help_world, status="handoff", when=now - timedelta(hours=1))
        for _ in range(2):
            _audit(help_world, "sin respuesta", run=run)
    _run(help_world, status="handoff", when=now - timedelta(days=31))
    _run(help_world, status="handoff", when=now + timedelta(days=1))
    for status in ("ok", "error", "blocked_by_budget"):
        _run(help_world, status=status)
    db.commit()
    assert pending_help()["derivaciones_a_persona"] == 2
    conversation.needs_human = False
    db.commit()
    assert pending_help()["derivaciones_a_persona"] == 2


@pytest.mark.parametrize(
    ("query", "expected"),
    [
        ("Llamar +56912345678 para configurar", "llamar [dato omitido] para configurar"),
        ("Tel (55) 1234-5678 o +56 (9) 8765.4321", "tel [dato omitido] o [dato omitido]"),
        ("Avisar a ANA.PEREZ+GPS@Example.COM", "avisar a [dato omitido]"),
        ("Correo a@b.cl y tel 912345678", "correo [dato omitido] y tel [dato omitido]"),
        ("Modelo FMB920 con 12 voltios", "modelo fmb920 con 12 voltios"),
    ],
)
def test_query_phone_and_email_redaction(help_world, query, expected):
    db, *_ = help_world
    _audit(help_world, query)
    db.commit()
    assert pending_help()["busquedas_sin_resultado"][0]["consulta"] == expected


def test_json_contains_only_report_fields_and_no_tenant_contact_or_message_data(help_world, capsys):
    db, tenant, contact, conversation, inbound = help_world
    _audit(help_world, "configurar equipo")
    db.commit()
    assert main(["ayuda-pendientes"]) == 0
    output = capsys.readouterr().out
    report = json.loads(output)
    assert set(report) == {"periodo_dias", "busquedas_sin_resultado", "derivaciones_a_persona"}
    assert set(report["busquedas_sin_resultado"][0]) == {
        "consulta",
        "herramienta",
        "veces",
        "ultima_vez",
    }
    for private in (
        str(tenant.id),
        str(contact.id),
        str(conversation.id),
        contact.phone_e164,
        tenant.name,
        contact.full_name,
        inbound.body,
    ):
        assert private not in output


@pytest.mark.parametrize("attempt_write", [False, True])
def test_report_transaction_is_read_only_and_keeps_all_tables_unchanged(
    help_world, monkeypatch, attempt_write
):
    db, *_ = help_world
    _audit(help_world, "configurar")
    db.commit()

    def snapshot():
        return {
            table.name: db.execute(select(table).order_by(*table.primary_key.columns)).all()
            for table in Base.metadata.sorted_tables
        }

    before = snapshot()
    db.commit()
    observed = []

    @contextmanager
    def inspect_scope():
        with session_scope() as session:
            yield session
            observed.append(session.scalar(text("SHOW transaction_read_only")))
            if attempt_write:
                session.execute(text("UPDATE organizaciones SET nombre = 'prohibido'"))

    monkeypatch.setattr("lockus.domain.ayuda.pending.session_scope", inspect_scope)
    if attempt_write:
        with pytest.raises(DBAPIError) as error:
            pending_help()
        assert error.value.orig.sqlstate == "25006"
    else:
        assert pending_help()["busquedas_sin_resultado"]
    assert observed == ["on"]
    assert snapshot() == before


@pytest.mark.parametrize(
    "option, value",
    [
        ("--dias", "0"),
        ("--dias", "366"),
        ("--dias", "-1"),
        ("--dias", "abc"),
        ("--limite", "0"),
        ("--limite", "501"),
        ("--limite", "-1"),
        ("--limite", "1.5"),
    ],
)
def test_invalid_cli_arguments_fail_before_opening_database(monkeypatch, capsys, option, value):
    def forbidden(**kwargs):
        raise AssertionError("Invalid arguments must not open a database")

    monkeypatch.setattr("lockus.commands.ayuda_pendientes.pending_help", forbidden)
    with pytest.raises(SystemExit) as error:
        main(["ayuda-pendientes", option, value])
    assert error.value.code == 2
    captured = capsys.readouterr()
    assert option in captured.err and "entero entre 1 y" in captured.err
    assert captured.out == ""


def test_empty_report_and_maximum_limit(clean_db, capsys):
    assert main(["ayuda-pendientes", "--dias", "1", "--limite", "500"]) == 0
    assert json.loads(capsys.readouterr().out) == {
        "periodo_dias": 1,
        "busquedas_sin_resultado": [],
        "derivaciones_a_persona": 0,
    }


def test_cli_database_error_does_not_print_exception_details(monkeypatch, capsys):
    def failure(**kwargs):
        raise SQLAlchemyError("private query or connection details")

    monkeypatch.setattr("lockus.commands.ayuda_pendientes.pending_help", failure)
    assert main(["ayuda-pendientes"]) == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err == "No se pudo consultar la ayuda pendiente.\n"
