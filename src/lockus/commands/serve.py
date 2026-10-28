"""Subcomando de arranque HTTP."""

import argparse

import uvicorn

from lockus.core.config import get_settings
from lockus.services.app_factory import SERVICES


def register(subparsers: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    parser = subparsers.add_parser("serve", help="inicia un servicio HTTP")
    parser.add_argument("--service", choices=SERVICES)
    parser.add_argument("--port", type=int)
    parser.add_argument("--host", default="127.0.0.1")
    parser.set_defaults(handler=run)


def run(args: argparse.Namespace) -> int:
    settings = get_settings()
    service = args.service if args.service is not None else settings.LOCKUS_SERVICE
    port = args.port if args.port is not None else settings.PORT
    uvicorn.run(SERVICES[service], host=args.host, port=port, access_log=False)
    return 0
