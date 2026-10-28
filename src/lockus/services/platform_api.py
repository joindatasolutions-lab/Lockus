"""API del panel."""

from lockus.api.router import include_discovered
from lockus.services.app_factory import create_app

app = create_app("platform-api")
include_discovered(app)
