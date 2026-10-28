"""Prueba HTTP de un proceso real, siempre con cierre del hijo."""

import argparse
import shutil
import socket
import subprocess
import sys
import time

import httpx2

from lockus.core.config import child_env
from lockus.services.app_factory import SERVICES


def register(subparsers: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    parser = subparsers.add_parser("smoke", help="comprueba un servicio local")
    parser.add_argument("--service", required=True, choices=SERVICES)
    parser.add_argument("--get", default="", metavar="RELPATH")
    parser.add_argument("--expect", default=None, metavar="TEXT")
    parser.set_defaults(handler=run)


def _probe(client: httpx2.Client, process: subprocess.Popen[bytes], service: str) -> bool:
    deadline = time.monotonic() + 30
    while time.monotonic() < deadline:
        if process.poll() is not None:
            return False
        try:
            response = client.get("/healthz")
            if response.status_code == 200:
                return bool(response.json() == {"status": "ok", "service": service})
        except httpx2.HTTPError:
            pass
        time.sleep(0.1)
    return False


def run(args: argparse.Namespace) -> int:
    executable = shutil.which("lockus")
    if executable is None:
        print("smoke failed: no se encontro lockus", file=sys.stderr)
        return 1
    try:
        with socket.socket() as listener:
            listener.bind(("127.0.0.1", 0))
            port = listener.getsockname()[1]
        process = subprocess.Popen(
            [executable, "serve", "--service", args.service, "--port", str(port)],
            env=child_env({}),
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        try:
            with httpx2.Client(
                base_url=f"http://127.0.0.1:{port}", timeout=1, trust_env=False
            ) as client:
                if not _probe(client, process, args.service):
                    print(f"smoke failed: {args.service} healthz", file=sys.stderr)
                    return 1
                if args.get or args.expect is not None:
                    response = client.get("/" + args.get.lstrip("/"))
                    if response.status_code != 200 or (
                        args.expect is not None and args.expect not in response.text
                    ):
                        print(f"smoke failed: {args.service} --get", file=sys.stderr)
                        return 1
        finally:
            if process.poll() is None:
                process.terminate()
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()
    except OSError, httpx2.HTTPError, ValueError:
        print(f"smoke failed: {args.service}", file=sys.stderr)
        return 1
    print(f"smoke ok: {args.service}")
    return 0
