"""Household user login/logout/status (037_User_Profiles) — real
per-account sessions, a separate credential model from
`048_Admin_Panel`'s single shared `ADMIN_PASSWORD` (see that feature's
own "Architecture decision" for why the two stay distinct while sharing
the same underlying session mechanism, `app/core/sessions.py`'s
`InMemorySessionStore`).

Unlike the admin panel (env-only credential, `available` means "is
ADMIN_PASSWORD set"), household accounts are DB-backed — `available`
here means "does at least one profile exist to log into yet", since a
fresh install starts with zero. `POST /api/v1/users` (app/api/v1/
endpoints/users.py) is the bootstrap path that creates the first one.
"""

from datetime import datetime

from fastapi import APIRouter, Cookie, Depends, HTTPException, Request, Response
from pydantic import BaseModel

from app.api.v1.deps import extract_bearer_token, get_user_auth_service, get_user_service
from app.core.config import Environment, get_settings
from app.domain.users import InvalidUserCredentials, User
from app.services.user_auth_service import UserAuthService
from app.services.user_service import UserService

router = APIRouter()

SESSION_COOKIE_NAME = "chintu_user_session"
# Broader than the admin panel's own cookie path (scoped to just
# /api/v1/admin) — a user session needs to reach /api/v1/settings too
# (see app/api/v1/endpoints/settings.py's optional per-user overlay),
# not just this module's own /auth and /users/me/* routes.
_COOKIE_PATH = "/api/v1"


class UserResponse(BaseModel):
    id: int
    username: str
    display_name: str
    avatar_color: str
    created_at: datetime


class AuthStatusResponse(BaseModel):
    available: bool
    authenticated: bool
    user: UserResponse | None


class LoginRequest(BaseModel):
    username: str
    password: str


class LoginResponse(BaseModel):
    authenticated: bool
    # Same dual-transport shape 038_Mobile_API established for admin
    # login — a native client stores this and replays it as
    # `Authorization: Bearer <session_token>`; the browser dashboard
    # relies purely on the cookie and never reads this field.
    session_token: str
    user: UserResponse


def to_user_response(user: User) -> UserResponse:
    return UserResponse(
        id=user.id,
        username=user.username,
        display_name=user.display_name,
        avatar_color=user.avatar_color,
        created_at=user.created_at,
    )


def _set_session_cookie(response: Response, session_id: str) -> None:
    # Same app_env=production-gated `secure` flag app/api/v1/endpoints/
    # admin.py's own `_set_session_cookie` already established.
    secure = get_settings().app_env is Environment.PRODUCTION
    response.set_cookie(
        key=SESSION_COOKIE_NAME,
        value=session_id,
        httponly=True,
        secure=secure,
        samesite="lax",
        path=_COOKIE_PATH,
    )


def _clear_session_cookie(response: Response) -> None:
    response.delete_cookie(key=SESSION_COOKIE_NAME, path=_COOKIE_PATH)


@router.get("/auth/status", response_model=AuthStatusResponse)
def get_auth_status(
    request: Request,
    chintu_user_session: str | None = Cookie(default=None),
    user_service: UserService = Depends(get_user_service),
    auth_service: UserAuthService = Depends(get_user_auth_service),
) -> AuthStatusResponse:
    session_id = chintu_user_session or extract_bearer_token(request.headers.get("authorization"))
    current_user = auth_service.get_current_user(session_id)
    return AuthStatusResponse(
        available=user_service.has_any_users(),
        authenticated=current_user is not None,
        user=to_user_response(current_user) if current_user is not None else None,
    )


@router.post("/auth/login", response_model=LoginResponse)
def login(
    body: LoginRequest,
    response: Response,
    auth_service: UserAuthService = Depends(get_user_auth_service),
) -> LoginResponse:
    try:
        session_id, user = auth_service.login(body.username, body.password)
    except InvalidUserCredentials as exc:
        raise HTTPException(status_code=401, detail=str(exc)) from exc
    _set_session_cookie(response, session_id)
    return LoginResponse(authenticated=True, session_token=session_id, user=to_user_response(user))


@router.post("/auth/logout", status_code=204, response_model=None)
def logout(
    request: Request,
    response: Response,
    chintu_user_session: str | None = Cookie(default=None),
    auth_service: UserAuthService = Depends(get_user_auth_service),
) -> None:
    session_id = chintu_user_session or extract_bearer_token(request.headers.get("authorization"))
    if session_id is not None:
        auth_service.logout(session_id)
    _clear_session_cookie(response)
