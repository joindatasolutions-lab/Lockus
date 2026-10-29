"""Salud global disponible solo para superadministracion."""

from datetime import datetime
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from lockus.api.deps import Database
from lockus.ops.health import platform_health
from lockus.security.rbac import require_role
from lockus.security.sessions import Principal

router = APIRouter(prefix="/api/v1/platform", tags=["platform-health"])
Admin = Annotated[Principal, Depends(require_role("super_admin"))]


class QueueHealth(BaseModel):
    pending: int
    dead: int


class IntegrationHealth(BaseModel):
    id: UUID
    name: str
    last_event_at: datetime | None


class PlatformHealth(BaseModel):
    queues: dict[str, QueueHealth]
    integrations: list[IntegrationHealth]
    next_partition_present: bool
    kill_switch: bool


@router.get("/health", response_model=PlatformHealth)
def health(actor: Admin, db: Database) -> object:
    return platform_health(db)
