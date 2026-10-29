"""Capture discovery responses for a Wialon integration."""

import argparse
import hashlib
import json
from typing import cast
from uuid import UUID

from lockus.core.config import resolve_secret
from lockus.db.models.capture import WialonRawPayload
from lockus.db.models.wialon import WialonIntegration
from lockus.db.session import session_scope
from lockus.integrations.wialon.client import HttpWialonClient
from lockus.integrations.wialon.discovery import discovery
from lockus.integrations.wialon.fake import FakeWialonClient
from lockus.integrations.wialon.redact import redact


def register(subparsers: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    parser = subparsers.add_parser("wialon-spike", help="captura respuestas Wialon")
    parser.add_argument("--integration", required=True, type=UUID)
    parser.add_argument("--fake", action="store_true")
    parser.set_defaults(handler=run)


def run(args: argparse.Namespace) -> int:
    with session_scope() as session:
        integration = session.get(WialonIntegration, args.integration)
        if integration is None:
            raise ValueError("Integration not found")
        session.expunge(integration)
        session.commit()
        client = (
            FakeWialonClient()
            if args.fake
            else HttpWialonClient(integration.base_url, integration.secret_ref)
        )
        secrets = () if args.fake else (resolve_secret(integration.secret_ref),)

        captured: list[dict[str, object]] = []

        def capture(response: dict[str, object]) -> None:
            payload = cast(dict[str, object], redact(response, secrets))
            captured.append(payload)

        def persist(payload: dict[str, object]) -> None:
            data = json.dumps(
                payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False
            ).encode("utf-8")
            session.add(
                WialonRawPayload(
                    tenant_id=integration.tenant_id,
                    integration_id=integration.id,
                    kind="discovery",
                    content_type="application/json",
                    sha256=hashlib.sha256(data).hexdigest(),
                    size_bytes=len(data),
                    payload=payload,
                )
            )

        try:
            capture(client.login())
            discovery(session, integration, client, capture)
            for payload in captured:
                persist(payload)
        finally:
            if isinstance(client, HttpWialonClient):
                client.close()
    return 0
