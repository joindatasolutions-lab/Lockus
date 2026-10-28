"""Procesamiento de eventos."""

from lockus.services.app_factory import create_app

app = create_app("event-worker")
