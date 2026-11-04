"""Session-protected help search for panel audiences."""

from typing import Annotated

from fastapi import APIRouter, Depends, Query

from lockus.api.deps import Database
from lockus.core.problems import Problem
from lockus.domain.ayuda.search import HelpSearchResponse, search_help
from lockus.security.rbac import require_role
from lockus.security.sessions import Principal

router = APIRouter(prefix="/api/v1/help", tags=["help"])
Reader = Annotated[Principal, Depends(require_role("admin", "viewer", "super_admin"))]


@router.get("", response_model=HelpSearchResponse)
def help_search(
    actor: Reader, db: Database, q: str = Query(min_length=1, max_length=300)
) -> object:
    if not q.strip():
        raise Problem(422, "invalid_help_query")
    return HelpSearchResponse(items=search_help(db, q, "operador"))
