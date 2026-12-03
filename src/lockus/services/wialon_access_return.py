"""Public browser routes for WhatsApp access through Wialon."""

from datetime import UTC, datetime

from fastapi import APIRouter, Request
from starlette.responses import HTMLResponse, RedirectResponse, Response

from lockus.core.config import get_settings
from lockus.db.session import session_scope
from lockus.integrations.wialon.client import HttpWialonClient
from lockus.integrations.wialon.fake import FakeWialonClient
from lockus.integrations.wialon.user_inventory import UserTokenClient
from lockus.messaging.wialon_access_exchange import exchange
from lockus.messaging.wialon_access_links import login_url, valid_link

router = APIRouter()
_HEADERS = {
    "Cache-Control": "no-store",
    "Referrer-Policy": "no-referrer",
    "Content-Security-Policy": (
        "default-src 'none'; style-src 'unsafe-inline'; frame-ancestors 'none'"
    ),
}


def result_page(success: bool) -> HTMLResponse:
    message = (
        "Listo. Ya puedes volver a WhatsApp."
        if success
        else "No pudimos completar el acceso. Vuelve a WhatsApp y pide un enlace nuevo."
    )
    return HTMLResponse(
        f"""<!doctype html>
<html lang="es-MX">
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Acceso con Wialon</title>
<main>{message}</main>
</html>""",
        headers=_HEADERS,
    )


def _client() -> UserTokenClient:
    settings = get_settings()
    if settings.WIALON_MODE == "fake":
        return FakeWialonClient()
    return HttpWialonClient(settings.WIALON_BASE_URL, "")


@router.get("/acceso/wialon/{nonce}", include_in_schema=False)
def open_link(nonce: str) -> Response:
    settings = get_settings()
    with session_scope() as db:
        if not settings.WIALON_INGRESS_PUBLIC_URL or not valid_link(db, nonce, datetime.now(UTC)):
            return result_page(False)
    return RedirectResponse(login_url(settings, nonce), status_code=302, headers=_HEADERS)


@router.get("/acceso/wialon/{nonce}/retorno", include_in_schema=False)
def return_from_wialon(nonce: str, request: Request) -> Response:
    query = request.query_params
    provider_error = query.get("svc_error", "0") != "0"
    credential = (
        None
        if provider_error
        else next(
            (
                query[key]
                for key in ("access_hash", "authHash", "auth_hash", "access_token")
                if query.get(key)
            ),
            None,
        )
    )
    result = exchange(nonce, credential, _client, provider_error=provider_error)
    if result is None:
        return HTMLResponse(
            "El acceso a Wialon sigue en curso. Actualiza esta página en unos segundos.",
            status_code=202,
            headers=_HEADERS,
        )
    return result_page(result)
