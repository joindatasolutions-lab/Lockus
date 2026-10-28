"""Rutas de sesion y credenciales."""

import ipaddress
from datetime import UTC, datetime

from fastapi import APIRouter, Request, Response

from lockus.api.deps import Authenticated, Database
from lockus.core.config import get_settings
from lockus.domain.accounts import authentication
from lockus.domain.accounts.schemas import ChangePassword, Login, UserView
from lockus.security.audit import audit

router = APIRouter(prefix="/api/v1/auth", tags=["auth"])


@router.post("/login")
def login(data: Login, request: Request, response: Response, db: Database) -> dict[str, UserView]:
    try:
        ip = str(ipaddress.ip_address(request.client.host)) if request.client else None
    except ValueError:
        ip = None
    user, token, csrf = authentication.login(
        db, data.email, data.password, ip, request.headers.get("user-agent")
    )
    settings = get_settings()
    for name, value, http_only in [("lockus_session", token, True), ("lockus_csrf", csrf, False)]:
        response.set_cookie(
            name, value, httponly=http_only, secure=settings.COOKIE_SECURE, samesite="lax", path="/"
        )
    response.headers["Cache-Control"] = "no-store"
    return {"user": UserView.model_validate(user)}


@router.get("/me")
def me(principal: Authenticated, response: Response) -> dict[str, UserView]:
    response.headers["Cache-Control"] = "no-store"
    return {"user": UserView.model_validate(principal.user)}


@router.post("/logout", status_code=204)
def logout(principal: Authenticated, db: Database, response: Response) -> None:
    principal.session.revoked_at = datetime.now(UTC)
    audit(db, principal.user, "auth.logout")
    response.delete_cookie("lockus_session", secure=get_settings().COOKIE_SECURE, httponly=True)
    response.delete_cookie("lockus_csrf", secure=get_settings().COOKIE_SECURE)


@router.post("/change-password", status_code=204)
def change_password(data: ChangePassword, principal: Authenticated, db: Database) -> None:
    authentication.change_password(db, principal.user, data.current_password, data.new_password)
