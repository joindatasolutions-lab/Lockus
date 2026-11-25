"""Synthetic global catalog and tool audit context without unit grants."""

import shutil
import tempfile
import uuid
from datetime import date
from pathlib import Path

import pytest
from sqlalchemy.orm import Session

from lockus.db.engine import get_engine
from lockus.db.models.ai import AIRun
from lockus.db.models.customers import Contact
from lockus.db.models.hardware import Hardware
from lockus.db.models.messaging import Conversation
from tests.support.factories import make_tenant


def hardware(model="FMB920", manufacturer="Teltonika", **kwargs):
    return Hardware(
        manufacturer=manufacturer,
        model=model,
        type="Rastreador sintético",
        compat_status="compatible_verificado",
        evidence_url="https://example.test/hardware",
        checked_at=date(2026, 11, 24),
        review_status="pendiente_revision",
        notes="Registro sintético",
        **kwargs,
    )


@pytest.fixture
def hardware_directory():
    directory = Path(tempfile.gettempdir()) / f"lockus-hardware-{uuid.uuid7()}"
    directory.mkdir()
    try:
        yield directory
    finally:
        assert directory.resolve().is_relative_to(Path(tempfile.gettempdir()).resolve())
        shutil.rmtree(directory)


@pytest.fixture
def hardware_world(clean_db):
    with Session(get_engine(), expire_on_commit=False) as db:
        tenant = make_tenant(db)
        contact = Contact(tenant_id=tenant.id, full_name="Sintético", phone_e164="+525555555551")
        db.add(contact)
        db.flush()
        conversation = Conversation(tenant_id=tenant.id, contact_id=contact.id, status="open")
        db.add(conversation)
        db.flush()
        run = AIRun(
            tenant_id=tenant.id,
            conversation_id=conversation.id,
            model="",
            status="ok",
            tokens_in=0,
            tokens_cached=0,
            tokens_out=0,
            latency_ms=0,
        )
        db.add(run)
        db.commit()
        yield db, tenant, contact, run
