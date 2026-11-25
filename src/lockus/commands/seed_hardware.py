"""CLI orchestration for importing the curated hardware catalog."""

import argparse

from sqlalchemy.exc import SQLAlchemyError

from lockus.domain.hardware.seed import seed_hardware


def register(subparsers: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    parser = subparsers.add_parser("seed-hardware", help="valida e importa el catalogo de hardware")
    parser.add_argument("--dry-run", action="store_true", help="valida sin abrir la BD")
    parser.set_defaults(handler=run)


def run(args: argparse.Namespace) -> int:
    try:
        count = seed_hardware(dry_run=args.dry_run)
    except ValueError as error:
        print(str(error))
        return 1
    except SQLAlchemyError:
        print("No se pudo importar el catalogo de hardware.")
        return 1
    print(f"Modelos {'validados' if args.dry_run else 'importados'}: {count}.")
    return 0
