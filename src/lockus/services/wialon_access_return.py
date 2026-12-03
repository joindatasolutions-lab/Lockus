"""Browser return page for a Wialon token delivered in the URL fragment."""

import base64
import hashlib
from urllib.parse import urlencode

from starlette.responses import HTMLResponse

from lockus.core.config import Settings

_SCRIPT = """
(async () => {
  const url = new URL(location.href);
  const fragment = new URLSearchParams(url.hash.slice(1));
  const rejected = fragment.has("svc_error") || url.searchParams.has("svc_error");
  const token = fragment.get("access_token");
  history.replaceState(null, "", url.pathname);
  const status = document.querySelector("main");
  const failure = "No pudimos iniciar sesión. Vuelve a WhatsApp.";
  if (rejected || !token || url.searchParams.has("access_token")
      || url.searchParams.has("access_hash")) {
    status.textContent = failure;
    return;
  }
  try {
    const response = await fetch(url.pathname.replace(/retorno$/, "token"), {
      method: "POST",
      headers: {"Content-Type": "application/json"},
      body: JSON.stringify({token}),
      credentials: "omit",
      redirect: "error",
      cache: "no-store"
    });
    status.textContent = response.ok ? "Listo, vuelve a WhatsApp" : failure;
  } catch {
    status.textContent = failure;
  }
})();
"""
_SCRIPT_HASH = base64.b64encode(hashlib.sha256(_SCRIPT.encode()).digest()).decode("ascii")


def fragment_response() -> HTMLResponse:
    return HTMLResponse(
        f"""<!doctype html>
<html lang="es-MX">
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Acceso con Wialon</title>
<main role="status">Validando tu acceso…</main>
<script>{_SCRIPT}</script>
</html>""",
        headers={
            "Cache-Control": "no-store",
            "Referrer-Policy": "no-referrer",
            "Content-Security-Policy": (
                f"default-src 'none'; script-src 'sha256-{_SCRIPT_HASH}'; connect-src 'self'; "
                "frame-ancestors 'none'; base-uri 'none'; form-action 'none'"
            ),
        },
    )


def login_url(settings: Settings, nonce: str) -> str:
    callback = f"{settings.WIALON_INGRESS_PUBLIC_URL.rstrip('/')}/acceso/wialon/{nonce}/retorno"
    query = urlencode(
        {
            "client_id": settings.WIALON_LOGIN_CLIENT_ID,
            "access_type": "0x100",
            "activation_time": "0",
            "duration": "600",
            "flags": "0x1",
            "lang": "es",
            "response_type": "hash",
            "redirect_uri": callback,
        }
    )
    return f"{settings.WIALON_LOGIN_URL}?{query}"
