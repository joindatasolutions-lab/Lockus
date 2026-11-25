"""Global read-only hardware tool with a separate writable audit transaction."""

import time
import uuid

from sqlalchemy import text

from lockus.db.models.ai import AIToolExecution
from lockus.db.session import session_scope
from lockus.domain.hardware.search import (
    NO_MATCH_NOTICE,
    count_hardware_matches,
    search_hardware,
)


def execute_hardware(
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
                return {"error": summary}
            if not isinstance(query, str) or not query.strip() or len(query) > 300:
                summary = "invalid_hardware_query"
                return {"error": summary}
            rows = search_hardware(session, query)
            total = count_hardware_matches(session, query)
            authorized = True
            summary = f"results:{len(rows)}"
            result: dict[str, object] = {
                "items": [row.model_dump(mode="json") for row in rows],
                "total": total,
            }
            if not rows:
                result["aviso"] = NO_MATCH_NOTICE
            elif any(row.estado_revision == "pendiente_revision" for row in rows):
                result["aviso"] = "Hay registros pendientes de revisión (pendiente_revision)."
            return result
    finally:
        with session_scope() as audit:
            audit.add(
                AIToolExecution(
                    tenant_id=tenant_id,
                    run_id=run_id,
                    tool_name="buscar_hardware",
                    authorized=authorized,
                    args=args,
                    result_summary=summary,
                    duration_ms=int((time.monotonic() - start) * 1000),
                )
            )
