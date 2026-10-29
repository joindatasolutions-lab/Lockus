"""Comando de prueba de carga."""

import argparse
import sys

from lockus.ops.load_test import run_load


def register(subparsers: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    parser = subparsers.add_parser("load-test", help="mide el ack del webhook")
    parser.add_argument("--requests", type=int, required=True)
    parser.add_argument("--concurrency", type=int, required=True)
    parser.set_defaults(handler=run)


def run(args: argparse.Namespace) -> int:
    try:
        return run_load(args.requests, args.concurrency)
    except (ValueError, RuntimeError) as exc:
        print(str(exc), file=sys.stderr)
        return 1
