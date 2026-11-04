"""Audience-scoped help tool with its audit in a separate writable transaction."""

import time
import uuid

from sqlalchemy import text

from lockus.db.models.ai import AIToolExecution
from lockus.db.session import session_scope
from lockus.domain.ayuda.search import search_help


def execute_help(
    tenant_id: uuid.UUID,
    run_id: uuid.UUID,
    args: dict[str, object],
    *,
    execute: bool,
) -> dict[str, object]:
    start = time.monotonic()
    authorized = False
    summary = "not_authorized"
    try:
        with session_scope() as session:
            session.execute(text("SET TRANSACTION READ ONLY"))
            query = args.get("query")
            if not execute:
                return {"error": "not_authorized"}
            if not isinstance(query, str) or not query.strip() or len(query) > 300:
                summary = "invalid_help_query"
                return {"error": summary}
            # Audience is chosen here, never from model-supplied arguments.
            rows = search_help(session, query, "contacto")
            authorized = True
            summary = f"results:{len(rows)}"
            return {"items": [row.model_dump() for row in rows]}
    finally:
        with session_scope() as audit:
            audit.add(
                AIToolExecution(
                    tenant_id=tenant_id,
                    run_id=run_id,
                    tool_name="buscar_ayuda",
                    authorized=authorized,
                    args=args,
                    result_summary=summary,
                    duration_ms=int((time.monotonic() - start) * 1000),
                )
            )
