"""Comando para el modelo de costos."""

import argparse
import json

from lockus.ops.costmodel import estimate


def register(subparsers: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    parser = subparsers.add_parser("cost-model", help="estima el costo mensual")
    parser.add_argument("--scenario", required=True, choices=("0.1x", "1x", "10x"))
    parser.set_defaults(handler=run)


def run(args: argparse.Namespace) -> int:
    print(json.dumps(estimate(args.scenario)))
    return 0
