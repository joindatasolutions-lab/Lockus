"""Descubrimiento extensible de routers de api/v1 mediante pkgutil."""

import importlib
import pkgutil
from types import ModuleType

from fastapi import APIRouter, FastAPI

from lockus.api import v1


def include_discovered(app: FastAPI | APIRouter, package: ModuleType = v1) -> None:
    for info in sorted(pkgutil.iter_modules(package.__path__), key=lambda item: item.name):
        module = importlib.import_module(f"{package.__name__}.{info.name}")
        router = getattr(module, "router", None)
        if isinstance(router, APIRouter):
            app.include_router(router)
