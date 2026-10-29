"""API del panel y archivos de la SPA."""

from pathlib import Path

from fastapi import HTTPException
from fastapi.responses import FileResponse

from lockus.api.router import include_discovered
from lockus.core.config import get_settings
from lockus.services.app_factory import create_app

app = create_app("platform-api")
include_discovered(app)
static_dir = Path(get_settings().STATIC_DIR).resolve()

if static_dir.is_dir():

    @app.get("/{path:path}", include_in_schema=False)
    def static_panel(path: str) -> FileResponse:
        if path.split("/", 1)[0] in {"api", "webhooks", "internal", "healthz", "health", "readyz"}:
            raise HTTPException(status_code=404)
        target = (static_dir / path).resolve()
        if not target.is_relative_to(static_dir):
            raise HTTPException(status_code=404)
        if target.is_file():
            cache = (
                "public, max-age=31536000, immutable" if path.startswith("assets/") else "no-cache"
            )
            return FileResponse(target, headers={"Cache-Control": cache})
        index = static_dir / "index.html"
        if not index.is_file():
            raise HTTPException(status_code=404)
        return FileResponse(index, headers={"Cache-Control": "no-cache"})
