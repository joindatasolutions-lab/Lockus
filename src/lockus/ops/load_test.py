"""Carga HTTP aislada contra una base de pruebas local."""

import json
import math
import shutil
import socket
import subprocess
import sys
import time
import uuid
from concurrent.futures import ThreadPoolExecutor

import httpx2
from sqlalchemy import create_engine, delete
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session

from lockus.commands.smoke import _probe
from lockus.core.config import child_env, get_settings
from lockus.db.models.capture import WialonRawPayload
from lockus.db.models.core import Tenant
from lockus.db.models.queue import InboxEvent
from lockus.db.models.wialon import Unit, WialonIntegration


def run_load(requests: int, concurrency: int) -> int:
    settings = get_settings()
    url = make_url(settings.TEST_DATABASE_URL)
    if (
        not url.database
        or not url.database.endswith("_test")
        or url.host not in ("127.0.0.1", "localhost", "::1")
        or "host" in url.query
        or requests < 1
        or concurrency < 1
    ):
        raise ValueError("Se requiere una base TCP *_test y cantidades positivas")
    env = child_env(
        {
            "ENVIRONMENT": "test",
            "DATABASE_URL": settings.TEST_DATABASE_URL,
            "TEST_DATABASE_URL": settings.TEST_DATABASE_URL,
            "LOADTEST_WEBHOOK_KEY": settings.LOADTEST_WEBHOOK_KEY,
        }
    )
    subprocess.run([sys.executable, "-m", "alembic", "upgrade", "head"], env=env, check=True)
    executable = shutil.which("lockus")
    if executable is None:
        raise RuntimeError("No se encontro lockus")
    engine = create_engine(url)
    tenant_id = uuid.uuid7()
    integration_id = uuid.uuid7()
    process = None
    try:
        with Session(engine) as db, db.begin():
            db.add(Tenant(id=tenant_id, slug=f"load-{tenant_id.hex}", name="Load test"))
            db.flush()
            db.add(
                WialonIntegration(
                    id=integration_id,
                    tenant_id=tenant_id,
                    name="Load test",
                    base_url="https://test.invalid",
                    secret_ref="LOADTEST_WEBHOOK_KEY",
                    webhook_secret_ref="LOADTEST_WEBHOOK_KEY",
                )
            )
            db.flush()
            db.add(
                Unit(
                    tenant_id=tenant_id,
                    integration_id=integration_id,
                    external_id="1",
                    name="Load test",
                )
            )
        with socket.socket() as listener:
            listener.bind(("127.0.0.1", 0))
            port = listener.getsockname()[1]
        process = subprocess.Popen(
            [executable, "serve", "--service", "integration-ingress", "--port", str(port)],
            env=env,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        with httpx2.Client(
            base_url=f"http://127.0.0.1:{port}", timeout=30, trust_env=False
        ) as client:
            if not _probe(client, process, "integration-ingress"):
                raise RuntimeError("Ingress no inicio")

            def send(index: int) -> tuple[float, bool]:
                start = time.perf_counter()
                try:
                    response = client.post(
                        f"/webhooks/wialon/{integration_id}",
                        params={"k": settings.LOADTEST_WEBHOOK_KEY},
                        json={"id": index},
                    )
                    return (time.perf_counter() - start) * 1000, response.status_code != 200
                except httpx2.HTTPError:
                    return (time.perf_counter() - start) * 1000, True

            with ThreadPoolExecutor(max_workers=concurrency) as pool:
                # Calentamiento descartado: la primera rafaga concurrente paga el arranque en frio
                # (pool, imports, autenticaciones sin cache). Se mide el estado estable.
                list(pool.map(send, range(-concurrency, 0)))
                results = list(pool.map(send, range(requests)))
        durations = sorted(item[0] for item in results)
        errors = sum(item[1] for item in results)
        p50 = durations[math.ceil(requests * 0.5) - 1]
        p95 = durations[math.ceil(requests * 0.95) - 1]
        print(
            json.dumps(
                {
                    "requests": requests,
                    "errors": errors,
                    "p50_ms": round(p50, 2),
                    "p95_ms": round(p95, 2),
                }
            )
        )
        return int(errors > 0 or p95 >= settings.LOAD_P95_MS)
    finally:
        if process is not None:
            process.terminate()
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()
        with Session(engine) as db, db.begin():
            for model in (InboxEvent, WialonRawPayload, Unit, WialonIntegration):
                db.execute(delete(model).where(model.tenant_id == tenant_id))
            db.execute(delete(Tenant).where(Tenant.id == tenant_id))
        engine.dispose()
