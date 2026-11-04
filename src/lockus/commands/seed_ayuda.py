"""CLI orchestration for importing user-supplied product help."""

import argparse

from sqlalchemy.exc import SQLAlchemyError

from lockus.domain.ayuda.seed import seed_help


def register(subparsers: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    parser = subparsers.add_parser("seed-ayuda", help="valida e importa articulos de ayuda")
    parser.add_argument("--dry-run", action="store_true", help="valida sin escribir en la BD")
    parser.set_defaults(handler=run)


def run(args: argparse.Namespace) -> int:
    try:
        count = seed_help(dry_run=args.dry_run)
    except ValueError as error:
        print(str(error))
        return 1
    except SQLAlchemyError:
        print("No se pudo importar la ayuda.")
        return 1
    print(f"Articulos {'validados' if args.dry_run else 'importados'}: {count}.")
    return 0
