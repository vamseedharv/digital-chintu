"""Admin panel authentication + a read-only system overview
(048_Admin_Panel). A minimal, single-shared-credential session gate
protecting only this router's own `/admin/*` routes — see
docs/features/048_Admin_Panel.md's "Auth scope decision" for why this
isn't the repo-wide, multi-user authentication system `037_User_Profiles`
will eventually be; every other `/api/v1` endpoint in this app remains
unauthenticated today, unchanged by this feature.

`/admin/overview` is protected via `Depends(require_admin_session)`
(see `app/api/v1/deps.py`); the `/admin/auth/*` routes below are
deliberately not, since they're what a caller uses to *obtain* a
session in the first place. The admin UI's own "Plugins" section
reuses the existing, pre-existing-and-already-public
`GET /api/v1/plugins` (`app/api/v1/endpoints/plugins.py`) rather than a
new protected route — see the feature doc's own "Scope decision" for
why: that data was already unauthenticated read-only metadata before
this feature existed, so this feature adds no new exposure by
building a nicer view over it.

`038_Mobile_API` extended every auth check here to accept a session id
from either the browser's own cookie *or* an `Authorization: Bearer`
header — the same underlying `AdminAuthService` session either way, no
second auth system. `POST /admin/auth/login` now also returns the raw
session id in its JSON body (`session_token`) precisely so a client
that can't rely on `HttpOnly` cookie persistence has something to
store and replay.

`040_Web_App` adds a per-client-IP `RateLimiter` (`app/core/rate_limit.py`)
in front of `POST /admin/auth/login` specifically — closing the "no rate
limiting on login attempts" gap `docs/architecture/06_SECURITY.md`'s own
"What this does not cover" flagged. A successful login resets the
caller's window; every attempt (successful or not) still counts against
it first, so a caller can't dodge the limit by retrying mid-window.
"""

from fastapi import APIRouter, Cookie, Depends, HTTPException, Request, Response
from pydantic import BaseModel

from app.api.v1.deps import extract_bearer_token, get_settings_service, require_admin_session
from app.core.config import Environment, get_settings
from app.core.plugins import DiscoveredPlugin
from app.core.rate_limit import RateLimiter
from app.domain.admin_auth import AdminAuthUnavailable, InvalidAdminCredentials
from app.services.admin_auth_service import AdminAuthService
from app.services.settings_service import SettingsService

router = APIRouter()

SESSION_COOKIE_NAME = "chintu_admin_session"
_COOKIE_PATH = "/api/v1/admin"

# (display name, app.state attribute) for every currently-registered
# service that exposes a simple `.available` property — deliberately not
# every optional integration in this app (weather/spotify/youtube/news/
# calendar each compute availability a different way, e.g. via their own
# status endpoint's own logic, not a uniform `.available` accessor) — see
# the feature doc's own "Scope decision" for why this list stays to the
# services already shaped consistently rather than a bespoke check per
# integration.
_FEATURE_SERVICES = (
    ("search", "search_service"),
    ("photo_frame", "photo_service"),
    ("file_manager", "file_manager_service"),
)


class AdminAuthStatusResponse(BaseModel):
    available: bool
    authenticated: bool


class AdminLoginRequest(BaseModel):
    password: str


class AdminLoginResponse(BaseModel):
    authenticated: bool
    # Also present for the browser dashboard's own cookie-based flow —
    # it simply never reads this field, still relying purely on the
    # cookie exactly as before 038_Mobile_API. A client that can't rely
    # on cookie persistence (a native mobile app) stores this instead
    # and sends it back as `Authorization: Bearer <session_token>` (see
    # app/api/v1/deps.py's `require_admin_session`). Documented security
    # trade-off: this does put the raw session id somewhere first-party
    # JS can read it (the fetch response), narrowing — but not
    # eliminating — the protection an `HttpOnly`-only cookie would give
    # against a *later* XSS payload reading `document.cookie`; see
    # docs/features/038_Mobile_API.md's "Auth/session model" section.
    session_token: str


class AdminFeatureStatus(BaseModel):
    name: str
    available: bool


class AdminOverviewResponse(BaseModel):
    app_name: str
    environment: str
    debug: bool
    features: list[AdminFeatureStatus]
    plugin_count: int


def _set_session_cookie(response: Response, session_id: str) -> None:
    # `secure` follows the same app_env=production signal
    # `debug`/`app_env` validation already couples to (see
    # app/core/config.py's own cross-field validator) — a deployment that
    # has explicitly declared itself production is also the one where a
    # Secure cookie can be assumed to travel over HTTPS (directly or via
    # a TLS-terminating reverse proxy); development/testing default to
    # plain HTTP on a LAN, where a Secure cookie would silently never be
    # sent at all.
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


@router.get("/admin/auth/status", response_model=AdminAuthStatusResponse)
def get_admin_auth_status(
    request: Request,
    chintu_admin_session: str | None = Cookie(default=None),
) -> AdminAuthStatusResponse:
    service: AdminAuthService = request.app.state.admin_auth_service
    session_id = chintu_admin_session or extract_bearer_token(request.headers.get("authorization"))
    return AdminAuthStatusResponse(
        available=service.available,
        authenticated=service.validate(session_id),
    )


def _client_key(request: Request) -> str:
    # Trusts `request.client.host` directly, not any client-supplied
    # `X-Forwarded-For` header (which would be trivially spoofable) — a
    # reverse proxy sitting in front of this app in a real deployment is
    # expected to set `request.client` correctly (e.g. via its own
    # trusted-proxy configuration), the same "reverse proxy's job" split
    # docs/architecture/06_SECURITY.md already draws for TLS termination.
    return request.client.host if request.client is not None else "unknown"


@router.post("/admin/auth/login", response_model=AdminLoginResponse)
def admin_login(
    request: Request, body: AdminLoginRequest, response: Response
) -> AdminLoginResponse:
    service: AdminAuthService = request.app.state.admin_auth_service
    limiter: RateLimiter = request.app.state.admin_login_rate_limiter
    client_key = _client_key(request)
    if not limiter.allow(client_key):
        raise HTTPException(status_code=429, detail="Too many login attempts. Try again later.")
    try:
        session_id = service.login(body.password)
    except AdminAuthUnavailable as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except InvalidAdminCredentials as exc:
        raise HTTPException(status_code=401, detail=str(exc)) from exc
    limiter.reset(client_key)
    _set_session_cookie(response, session_id)
    return AdminLoginResponse(authenticated=True, session_token=session_id)


@router.post("/admin/auth/logout", status_code=204, response_model=None)
def admin_logout(
    request: Request,
    response: Response,
    chintu_admin_session: str | None = Cookie(default=None),
) -> None:
    service: AdminAuthService = request.app.state.admin_auth_service
    session_id = chintu_admin_session or extract_bearer_token(request.headers.get("authorization"))
    if session_id is not None:
        service.logout(session_id)
    _clear_session_cookie(response)


@router.get(
    "/admin/overview",
    response_model=AdminOverviewResponse,
    dependencies=[Depends(require_admin_session)],
)
def get_admin_overview(
    request: Request, settings_service: SettingsService = Depends(get_settings_service)
) -> AdminOverviewResponse:
    settings = get_settings()
    app_name = settings_service.get_effective_settings().app_name
    features = [
        AdminFeatureStatus(
            name=name,
            available=bool(getattr(getattr(request.app.state, attr, None), "available", False)),
        )
        for name, attr in _FEATURE_SERVICES
    ]
    features.append(
        AdminFeatureStatus(
            name="secrets",
            available=getattr(request.app.state, "secret_encryptor", None) is not None,
        )
    )
    discovered: list[DiscoveredPlugin] = getattr(request.app.state, "plugins", [])
    return AdminOverviewResponse(
        app_name=app_name,
        environment=settings.app_env,
        debug=settings.debug,
        features=features,
        plugin_count=len(discovered),
    )
