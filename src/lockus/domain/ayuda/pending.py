"""Cross-tenant help gaps from tool audits, with a read-only, private report."""

import re
from datetime import UTC, datetime, timedelta
from typing import TypedDict

from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from lockus.db.models.ai import AIRun, AIToolExecution
from lockus.db.session import session_scope

_EMAIL = re.compile(r"[\w.!#$%&'*+/=?^`{|}~-]+@[\w-]+(?:\.[\w-]+)+")
_PHONE = re.compile(r"(?<!\d)\+?\(?\d(?:[\s().-]*\d){6,}\)?(?!\d)")


class PendingSearch(TypedDict):
    consulta: str
    herramienta: str
    veces: int
    ultima_vez: str


class PendingHelpReport(TypedDict):
    periodo_dias: int
    busquedas_sin_resultado: list[PendingSearch]
    derivaciones_a_persona: int


def _pending_searches(
    session: Session, start: datetime, end: datetime, limit: int
) -> list[PendingSearch]:
    query = AIToolExecution.args["query"].as_string()
    # Only the query text is read from arguments; other keys can contain private data.
    statement = (
        select(query, AIToolExecution.tool_name, func.count(), func.max(AIToolExecution.created_at))
        .where(
            AIToolExecution.tool_name.in_(("buscar_ayuda", "buscar_hardware")),
            AIToolExecution.result_summary == "results:0",
            AIToolExecution.created_at >= start,
            AIToolExecution.created_at <= end,
            func.jsonb_typeof(AIToolExecution.args["query"]) == "string",
        )
        .group_by(query, AIToolExecution.tool_name)
    )
    groups: dict[tuple[str, str], tuple[int, datetime]] = {}
    # SQL reduces repeated raw queries; Python's split also handles Unicode whitespace.
    for raw_query, tool, count, latest in session.execute(statement).yield_per(1000):
        normalized = " ".join(raw_query.lower().split())
        if not normalized:
            continue
        key = (normalized, tool)
        previous_count, previous_latest = groups.get(key, (0, latest))
        groups[key] = (previous_count + count, max(previous_latest, latest))
    ordered = sorted(
        groups.items(), key=lambda item: (-item[1][0], -item[1][1].timestamp(), item[0])
    )
    return [
        PendingSearch(
            consulta=_PHONE.sub("[dato omitido]", _EMAIL.sub("[dato omitido]", query_text)),
            herramienta=tool,
            veces=count,
            ultima_vez=latest.astimezone(UTC).isoformat(),
        )
        for (query_text, tool), (count, latest) in ordered[:limit]
    ]


def pending_help(*, days: int = 30, limit: int = 50) -> PendingHelpReport:
    """Count handoff runs, rather than the undated needs_human conversation flag."""
    if not 1 <= days <= 365 or not 1 <= limit <= 500:
        raise ValueError("El período debe ser de 1 a 365 días y el límite de 1 a 500.")
    now = datetime.now(UTC)
    start = now - timedelta(days=days)
    with session_scope() as session:
        session.execute(text("SET TRANSACTION READ ONLY"))
        searches = _pending_searches(session, start, now, limit)
        handoffs = session.scalar(
            select(func.count())
            .select_from(AIRun)
            .where(AIRun.status == "handoff", AIRun.created_at >= start, AIRun.created_at <= now)
        )
        return PendingHelpReport(
            periodo_dias=days,
            busquedas_sin_resultado=searches,
            derivaciones_a_persona=handoffs or 0,
        )
