"""Dependencias publicas para rutas presentes y futuras."""

from typing import Annotated

from fastapi import Depends

from lockus.security.rbac import TenantContext, tenant_context
from lockus.security.sessions import Authenticated, Database, current_session

TenantScope = Annotated[TenantContext, Depends(tenant_context)]
__all__ = ["Authenticated", "Database", "TenantScope", "current_session", "tenant_context"]
