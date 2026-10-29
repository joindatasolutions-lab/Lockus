"""Super-admin global kill switch."""

from typing import Annotated

from fastapi import APIRouter, Depends
from pydantic import BaseModel, ConfigDict, Field

from lockus.api.deps import Database
from lockus.finops.killswitch import kill_switch_active
from lockus.finops.switch_admin import set_switch
from lockus.security.rbac import require_role
from lockus.security.sessions import Principal

router = APIRouter(prefix="/api/v1/settings", tags=["settings"])
Admin = Annotated[Principal, Depends(require_role("super_admin"))]


class SwitchInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    enabled: bool
    reason: str = Field(min_length=10, max_length=500)


@router.get("/kill-switch")
def get_switch(actor: Admin, db: Database) -> dict[str, bool]:
    return {"enabled": kill_switch_active(db)}


@router.put("/kill-switch")
def update_switch(data: SwitchInput, actor: Admin, db: Database) -> dict[str, bool]:
    set_switch(db, data.enabled, data.reason, actor.user.id)
    return {"enabled": data.enabled}
