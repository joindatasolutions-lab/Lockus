"""CLI orchestration for the read-only knowledge-gap report."""

import argparse
import json
import sys
from collections.abc import Callable

from sqlalchemy.exc import SQLAlchemyError

from lockus.domain.ayuda.pending import pending_help


def _bounded_integer(maximum: int) -> Callable[[str], int]:
    def parse(value: str) -> int:
        message = f"debe ser un entero entre 1 y {maximum}"
        try:
            number = int(value)
        except ValueError:
            raise argparse.ArgumentTypeError(message) from None
        if not 1 <= number <= maximum:
            raise argparse.ArgumentTypeError(message)
        return number

    return parse


def register(subparsers: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    parser = subparsers.add_parser(
        "ayuda-pendientes", help="informa búsquedas sin respuesta y derivaciones a personas"
    )
    parser.add_argument(
        "--dias",
        type=_bounded_integer(365),
        default=30,
        help="período en días (1 a 365; 30 por defecto)",
    )
    parser.add_argument(
        "--limite",
        type=_bounded_integer(500),
        default=50,
        help="máximo de filas (1 a 500; 50 por defecto)",
    )
    parser.set_defaults(handler=run)


def run(args: argparse.Namespace) -> int:
    try:
        report = pending_help(days=args.dias, limit=args.limite)
    except SQLAlchemyError, ValueError:
        print("No se pudo consultar la ayuda pendiente.", file=sys.stderr)
        return 1
    print(json.dumps(report, ensure_ascii=False))
    return 0
