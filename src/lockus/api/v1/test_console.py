"""Consola de pruebas con autorizacion y alcance de organizacion."""

from decimal import Decimal
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field

from lockus.api.deps import Database, TenantScope
from lockus.ops import test_console
from lockus.security.audit import deny
from lockus.security.rbac import require_role
from lockus.security.sessions import Principal

router = APIRouter(prefix="/api/v1/test-console", tags=["test-console"])
Admin = Annotated[Principal, Depends(require_role("super_admin"))]
ReplayActor = Annotated[Principal, Depends(require_role("admin", "super_admin"))]


class ReplayInput(BaseModel):
    integration_id: UUID
    payload_ids: list[UUID] = Field(min_length=1, max_length=100)


class ReplayResult(BaseModel):
    test_run_id: UUID
    inbox_created: int


class SimulateInput(BaseModel):
    phone: str = Field(pattern=r"^\+[1-9][0-9]{7,14}$")
    body: str = Field(min_length=1, max_length=4096)


class SimulationResult(BaseModel):
    test_run_id: UUID


class RunResult(BaseModel):
    test_run_id: UUID
    status: str
    outbound_by_status: dict[str, int]
    cost_estimated_usd: Decimal


class TraceMessage(BaseModel):
    id: UUID
    status: str


class TraceUsage(BaseModel):
    source_id: UUID
    cost_estimated_usd: Decimal | None
    cost_status: str


class TraceResult(BaseModel):
    gps_event_id: UUID
    inbox_event_id: UUID | None
    inbox_status: str | None
    raw_payload_id: UUID | None
    messages: list[TraceMessage]
    outbox: list[TraceMessage]
    usage: list[TraceUsage]


@router.post("/replay", response_model=ReplayResult)
def replay(
    data: ReplayInput, request: Request, actor: ReplayActor, db: Database, context: TenantScope
) -> object:
    if actor.user.role == "admin" and not actor.user.can_use_test_mode:
        deny(db, actor.user, request)
    identifier, count = test_console.replay(
        db, context.tenant_id, actor.user.id, data.integration_id, data.payload_ids
    )
    db.commit()
    test_console.wake_worker(identifier)
    return {"test_run_id": identifier, "inbox_created": count}


@router.post("/simulate-inbound", response_model=SimulationResult)
def simulate(data: SimulateInput, actor: Admin, db: Database, context: TenantScope) -> object:
    identifier = test_console.simulate(db, context.tenant_id, actor.user.id, data.phone, data.body)
    db.commit()
    test_console.wake_worker(identifier)
    return {"test_run_id": identifier}


@router.get("/runs/{identifier}", response_model=RunResult)
def run(identifier: UUID, actor: Admin, db: Database, context: TenantScope) -> object:
    return test_console.run_result(db, context.tenant_id, identifier)


@router.get("/trace/{identifier}", response_model=TraceResult)
def trace(identifier: UUID, actor: Admin, db: Database, context: TenantScope) -> object:
    return test_console.trace(db, context.tenant_id, identifier)
