"""Subcomando para preparar particiones futuras."""

import argparse

from lockus.db.partitions import ensure_partitions
from lockus.db.session import session_scope


def register(subparsers: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    parser = subparsers.add_parser("ensure-partitions", help="prepara particiones mensuales")
    parser.add_argument("--months-ahead", type=int, default=3)
    parser.set_defaults(handler=run)


def run(args: argparse.Namespace) -> int:
    with session_scope() as session:
        count = ensure_partitions(session, months_ahead=args.months_ahead)
    print(f"Particiones comprobadas: {count}")
    return 0
