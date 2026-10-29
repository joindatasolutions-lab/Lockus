"""Procesamiento de mensajeria."""

from lockus.messaging.worker import process_send
from lockus.queue.inbox import HANDLERS
from lockus.services.app_factory import create_app

HANDLERS["send_message"] = process_send
app = create_app("messaging-worker")
