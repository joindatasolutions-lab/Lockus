"""Descubre todos los modelos presentes y futuros antes de usar la metadata."""

import importlib
import pkgutil
import sys
from types import ModuleType


def import_submodules(package: ModuleType) -> None:
    """Importa los modulos de un paquete, incluidos sus subpaquetes."""
    for module in pkgutil.iter_modules(package.__path__, package.__name__ + "."):
        imported = importlib.import_module(module.name)
        if module.ispkg:
            import_submodules(imported)


import_submodules(sys.modules[__name__])
