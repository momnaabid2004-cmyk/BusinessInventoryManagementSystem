from fastapi import APIRouter, Cookie, Header, Request, Response

from app.api.v1.deps import CurrentActor, CurrentSession
from app.core.config import get_settings
from app.core.exceptions import Forbidden, Unauthorized
from app.core.ratelimit import limiter
from app.core.security import PERMISSIONS
from app.modules.users import service

router = APIRouter(prefix="/auth", tags=["auth"])
COOKIE, PATH = "refresh_token", "/api/v1/auth"


def _respond(response: Response, tokens: dict) -> dict:
    settings = get_settings()
    response.set_cookie(COOKIE, tokens.pop("refresh_token"), httponly=True, samesite="lax",
                        secure=settings.cookie_secure, path=PATH,
                        max_age=settings.refresh_token_days * 86400)
    tokens["permissions"] = sorted(PERMISSIONS[tokens["user"]["role"]])
    return tokens


def _csrf_guard(requested_with: str | None) -> None:
    # Cross-site pages cannot send custom headers without passing the CORS check.
    if requested_with != "fetch":
        raise Forbidden("Missing X-Requested-With header")


@router.post("/login")
def login(body: service.LoginRequest, request: Request, response: Response):
    client = request.client.host if request.client else "?"
    limiter.check(f"login:{client}", get_settings().login_rate_limit_per_minute)
    return _respond(response, service.login(body))


@router.post("/refresh")
def refresh(response: Response, refresh_token: str | None = Cookie(None),
            x_requested_with: str | None = Header(None)):
    _csrf_guard(x_requested_with)
    if not refresh_token:
        raise Unauthorized("Please sign in")
    return _respond(response, service.refresh(refresh_token))


@router.post("/logout", status_code=204)
def logout(session: CurrentSession, response: Response):
    service.logout(session[1])
    response.delete_cookie(COOKIE, path=PATH)


@router.get("/me")
def me(actor: CurrentActor):
    return {"id": actor.user_id, "username": actor.username, "role": actor.role,
            "permissions": sorted(PERMISSIONS[actor.role])}


@router.post("/change-password", status_code=204)
def change_password(body: service.PasswordChange, session: CurrentSession):
    limiter.check(f"password:{session[0].user_id}", 5)
    service.change_password(session[0], session[1], body)
