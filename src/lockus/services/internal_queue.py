"""Composicion de rutas internas para los dos workers."""

from typing import Annotated

from fastapi import APIRouter, Depends, Response
from pydantic import BaseModel, Field

from lockus.core.problems import Problem
from lockus.db.models.queue import InboxEvent, OutboxEvent
from lockus.queue.inbox import drain_batch
from lockus.queue.internal_auth import require_internal_caller
from lockus.queue.pubsub import Publisher, get_publisher
from lockus.queue.sweeps import SWEEPS, load_all


class PushMessage(BaseModel):
    data: str = ""
    attributes: dict[str, str] = Field(default_factory=dict)
    messageId: str = ""


class PushEnvelope(BaseModel):
    message: PushMessage
    subscription: str = ""


def queue_router(service: str) -> APIRouter:
    table: type[InboxEvent] | type[OutboxEvent] = (
        InboxEvent if service == "event-worker" else OutboxEvent
    )
    other_sweep = "requeue-stale-outbox" if table is InboxEvent else "requeue-stale-inbox"
    router = APIRouter(prefix="/internal", dependencies=[Depends(require_internal_caller)])
    load_all()

    @router.post("/pubsub/push", status_code=204)
    def push(
        body: PushEnvelope, publisher: Annotated[Publisher, Depends(get_publisher)]
    ) -> Response:
        if service == "messaging-worker":
            from lockus.messaging.worker import drain_outbox

            drain_outbox(publisher)
        else:
            drain_batch(table, publisher)
        return Response(status_code=204)

    @router.post("/sweeps/{name}")
    def run_sweep(name: str) -> dict[str, int]:
        handler = SWEEPS.get(name)
        if (
            handler is None
            or name == other_sweep
            or (name == "rollup-usage" and service != "event-worker")
        ):
            raise Problem(404, "not_found")
        return handler()

    return router
