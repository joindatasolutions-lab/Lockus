"""Full-text, audience, read-only and metering acceptance with synthetic content."""

import json
import uuid

import pytest
from sqlalchemy import func, select, text
from sqlalchemy.exc import DBAPIError

from lockus.ai.client import AIResponse, FakeAIClient, ToolCall
from lockus.ai.gateway import answer_inbound
from lockus.ai.handoff import HANDOFF_TEXT
from lockus.ai.tools import execute_tool
from lockus.db.base import Base
from lockus.db.models.ai import AIRun, AIToolExecution
from lockus.db.models.ayuda import HelpArticle
from lockus.db.models.finops import UsageEvent
from lockus.domain.ayuda.search import search_help

pytestmark = pytest.mark.db


def article(title="Prueba sintética", audience="ambos", active=True):
    return HelpArticle(
        title=title,
        body="Las señales sintéticas permiten probar esta ayuda ficticia.",
        source="Fuente sintética",
        audience=audience,
        is_active=active,
    )


def test_spanish_search_filters_before_limit_and_returns_sources(help_world):
    db, *_ = help_world
    db.add_all(
        [
            article("Señales contacto", "contacto"),
            article("Señales compartidas"),
            article("Señales internas", "operador"),
            article("Señales inactivas", active=False),
            *[article(f"Señales extra {n}", "contacto") for n in range(4)],
        ]
    )
    db.commit()
    # Singular/plural and accent processing require the Spanish full-text dictionary.
    results = search_help(db, "señal", "contacto")
    assert len(results) == 3
    assert all(row.fuente == "Fuente sintética" and row.extracto for row in results)
    assert not {"Señales internas", "Señales inactivas"} & {r.titulo for r in results}
    assert {r.titulo for r in search_help(db, "señal", "operador")} == {
        "Señales internas",
        "Señales compartidas",
    }
    assert search_help(db, "inexistentezz", "contacto") == []


def test_fake_help_answer_uses_tool_source_and_metering_without_unit_access(
    help_world, monkeypatch
):
    db, tenant, contact, conversation, inbound = help_world
    row = article()
    db.add(row)
    db.commit()

    def forbidden(*args):
        raise AssertionError("Help must not authorize units")

    monkeypatch.setattr("lockus.ai.tools.authorize_unit_access", forbidden)
    answer = f"{row.body} Fuente: {row.source} ({row.title})."
    fake = FakeAIClient(
        [
            AIResponse(calls=[ToolCall("help", "buscar_ayuda", {"query": "señales"})], tokens_in=7),
            AIResponse(text=answer, tokens_out=9),
        ]
    )
    assert answer_inbound(db, inbound, client=fake) == answer
    output = json.loads(fake.inputs[1][-1]["output"])
    item = output["items"][0]
    assert item["titulo"] == row.title and item["fuente"] == row.source
    # ts_headline devuelve un fragmento del cuerpo (puede omitir palabras vacias de los extremos).
    assert item["extracto"] and item["extracto"] in row.body
    db.expire_all()
    assert not db.get(type(conversation), conversation.id).needs_human
    usage = db.scalar(select(UsageEvent).where(UsageEvent.kind == "openai_call"))
    assert usage.tokens_in == 7 and usage.tokens_out == 9


@pytest.mark.parametrize("operator_only", [False, True])
def test_empty_help_forces_fixed_handoff_and_needs_human(help_world, operator_only):
    db, tenant, contact, conversation, inbound = help_world
    if operator_only:
        db.add(article(audience="operador"))
        db.commit()
    fake = FakeAIClient(
        [
            AIResponse(calls=[ToolCall("help", "buscar_ayuda", {"query": "señales"})]),
            AIResponse(text="Invented model memory must never be used"),
        ]
    )
    assert answer_inbound(db, inbound, client=fake) == HANDOFF_TEXT
    assert len(fake.inputs) == 1
    db.expire_all()
    assert db.get(type(conversation), conversation.id).needs_human
    assert db.scalar(select(AIRun)).status == "handoff"


@pytest.mark.parametrize("attempt_write", [False, True])
def test_help_readonly_one_audit_and_no_business_writes(help_world, monkeypatch, attempt_write):
    db, tenant, contact, conversation, inbound = help_world
    run = AIRun(
        id=uuid.uuid7(),
        tenant_id=tenant.id,
        conversation_id=conversation.id,
        model="",
        status="ok",
        tokens_in=0,
        tokens_cached=0,
        tokens_out=0,
        latency_ms=0,
    )
    db.add_all([run, article()])
    db.commit()
    tables = [t for t in Base.metadata.sorted_tables if t.name != AIToolExecution.__tablename__]

    def snapshot():
        return {
            t.name: db.execute(select(t).order_by(*t.primary_key.columns)).all() for t in tables
        }

    before = snapshot()
    db.commit()
    original = search_help
    observed = []

    def inspect(session, query, audience):
        observed.append(session.scalar(text("SHOW transaction_read_only")))
        if attempt_write:
            session.execute(text("UPDATE articulos_ayuda SET activo = false"))
        return original(session, query, audience)

    monkeypatch.setattr("lockus.ai.help_tool.search_help", inspect)
    if attempt_write:
        with pytest.raises(DBAPIError):
            execute_tool(tenant.id, contact.id, run.id, "buscar_ayuda", {"query": "señales"})
    else:
        assert execute_tool(tenant.id, contact.id, run.id, "buscar_ayuda", {"query": "señales"})[
            "items"
        ]
    assert observed == ["on"]
    assert snapshot() == before
    audits = db.scalars(select(AIToolExecution)).all()
    assert len(audits) == 1 and audits[0].tool_name == "buscar_ayuda"
    assert audits[0].authorized is (not attempt_write)
    assert db.scalar(select(func.count()).select_from(AIToolExecution)) == 1
