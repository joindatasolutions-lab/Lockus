"""Procesamiento de mensajeria."""

from lockus.services.app_factory import create_app

app = create_app("messaging-worker")
