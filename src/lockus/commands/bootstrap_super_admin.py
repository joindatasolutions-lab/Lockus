"""CLI de alta inicial; nunca imprime credenciales ni errores internos."""

import argparse

from pydantic import ValidationError
from sqlalchemy.exc import SQLAlchemyError

from lockus.core.config import get_settings
from lockus.core.problems import Problem
from lockus.db.session import session_scope
from lockus.domain.accounts.bootstrap import bootstrap


def register(subparsers: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    parser = subparsers.add_parser("bootstrap-super-admin", help="crea el primer super_admin")
    parser.set_defaults(handler=run)


def run(_args: argparse.Namespace) -> int:
    try:
        settings = get_settings()
        if not settings.BOOTSTRAP_SUPER_ADMIN_EMAIL or not settings.BOOTSTRAP_SUPER_ADMIN_PASSWORD:
            print("Defina BOOTSTRAP_SUPER_ADMIN_EMAIL y BOOTSTRAP_SUPER_ADMIN_PASSWORD.")
            return 1
        with session_scope() as db:
            bootstrap(
                db, settings.BOOTSTRAP_SUPER_ADMIN_EMAIL, settings.BOOTSTRAP_SUPER_ADMIN_PASSWORD
            )
    except Problem, ValidationError, SQLAlchemyError:
        print("No se pudo inicializar el super_admin; revise la configuracion.")
        return 1
    print("Super_admin inicializado.")
    return 0
