"""Punto de entrada del CLI `lockus`: descubre subcomandos en `lockus.commands`."""

import argparse
import importlib
import pkgutil
import sys
from collections.abc import Sequence

from lockus import __version__, commands


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="lockus", description="Plataforma Lockus")
    parser.add_argument("--version", action="store_true", help="muestra la version y sale")
    subparsers = parser.add_subparsers(dest="command")
    for module_info in pkgutil.iter_modules(commands.__path__):
        module = importlib.import_module(f"{commands.__name__}.{module_info.name}")
        module.register(subparsers)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)
    if args.version:
        sys.stdout.reconfigure(newline="\n")  # type: ignore[union-attr]
        sys.stdout.write(f"lockus {__version__}\n")
        sys.stdout.flush()
        return 0
    handler = getattr(args, "handler", None)
    if handler is None:
        parser.print_help()
        return 1
    return int(handler(args))
