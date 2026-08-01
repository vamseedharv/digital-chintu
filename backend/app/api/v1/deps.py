"""Shared FastAPI dependency providers for the v1 API."""

from fastapi import Cookie, Depends, HTTPException, Request, WebSocket
from sqlalchemy.orm import Session

from app.core.sessions import InMemorySessionStore
from app.db.session import get_db
from app.domain.secrets import Encryptor
from app.domain.users import User
from app.repositories.alarm_repository import AlarmRepository
from app.repositories.context_memory_repository import ContextMemoryRepository
from app.repositories.note_repository import NoteRepository
from app.repositories.notification_repository import NotificationRepository
from app.repositories.push_device_repository import PushDeviceRepository
from app.repositories.reminder_repository import ReminderRepository
from app.repositories.secrets_repository import SecretsRepository
from app.repositories.settings_repository import SettingsRepository
from app.repositories.shopping_item_repository import ShoppingItemRepository
from app.repositories.todo_repository import TodoRepository
from app.repositories.user_repository import UserRepository
from app.repositories.user_settings_repository import UserSettingsRepository
from app.services.admin_auth_service import AdminAuthService
from app.services.alarm_service import AlarmService
from app.services.context_memory_service import ContextMemoryService
from app.services.note_service import NoteService
from app.services.notification_service import NotificationService
from app.services.push_device_service import PushDeviceService
from app.services.reminder_service import ReminderService
from app.services.secrets_service import SecretsService
from app.services.settings_service import SettingsService
from app.services.shopping_list_service import ShoppingListService
from app.services.todo_service import TodoService
from app.services.user_auth_service import UserAuthService
from app.services.user_service import UserService
from app.services.user_settings_service import UserSettingsService


def get_settings_service(db: Session = Depends(get_db)) -> SettingsService:
    return SettingsService(SettingsRepository(db))


def get_user_settings_service(db: Session = Depends(get_db)) -> UserSettingsService:
    return UserSettingsService(UserSettingsRepository(db))


def get_context_memory_service(db: Session = Depends(get_db)) -> ContextMemoryService:
    return ContextMemoryService(ContextMemoryRepository(db))


def get_reminder_service(db: Session = Depends(get_db)) -> ReminderService:
    return ReminderService(ReminderRepository(db))


def get_notification_service(db: Session = Depends(get_db)) -> NotificationService:
    return NotificationService(NotificationRepository(db))


def get_alarm_service(db: Session = Depends(get_db)) -> AlarmService:
    return AlarmService(AlarmRepository(db))


def get_todo_service(db: Session = Depends(get_db)) -> TodoService:
    return TodoService(TodoRepository(db))


def get_shopping_list_service(db: Session = Depends(get_db)) -> ShoppingListService:
    return ShoppingListService(ShoppingItemRepository(db))


def get_note_service(db: Session = Depends(get_db)) -> NoteService:
    return NoteService(NoteRepository(db))


def get_push_device_service(db: Session = Depends(get_db)) -> PushDeviceService:
    return PushDeviceService(PushDeviceRepository(db))


def get_user_service(db: Session = Depends(get_db)) -> UserService:
    return UserService(UserRepository(db), UserSettingsRepository(db))


def get_user_auth_service(request: Request, db: Session = Depends(get_db)) -> UserAuthService:
    """Combines a per-request DB dependency (like every other
    `get_*_service` here) with `app.state.user_session_store` — the one
    long-lived, in-memory session store shared by every request, the
    same "cheap singleton on app.state, read fresh via request.app.state
    so tests can swap it after create_app()" pattern
    `get_secrets_service`'s own `secret_encryptor` already established
    for a different startup-constructed singleton."""
    sessions: InMemorySessionStore[int] = request.app.state.user_session_store
    return UserAuthService(UserRepository(db), sessions)


def extract_bearer_token(authorization_header: str | None) -> str | None:
    """`Authorization: Bearer <token>` — the mobile-friendly alternative
    to the cookie (038_Mobile_API): a native client can't rely on an
    `HttpOnly` cookie jar the way a browser does, so it stores the
    session id returned in `POST /admin/auth/login`'s own response body
    and sends it back as a header instead. Case-insensitive scheme name
    per RFC 7235; anything else (missing header, wrong scheme, blank
    token) returns `None` rather than raising, so the caller can fall
    through to "unauthenticated" the same way a missing cookie already
    does."""
    if authorization_header is None:
        return None
    scheme, _, token = authorization_header.partition(" ")
    if scheme.lower() != "bearer" or not token:
        return None
    return token


def require_admin_session(
    request: Request, chintu_admin_session: str | None = Cookie(default=None)
) -> None:
    """Gate for every protected `/api/v1/admin/*` route (048_Admin_Panel)
    — `401` for a missing, unknown, or expired session, indistinguishable
    from each other so nothing about *why* it failed is leaked to an
    unauthenticated caller. Deliberately the only auth gate anywhere in
    this app today; see docs/features/048_Admin_Panel.md's "Auth scope
    decision" for why every other endpoint stays unauthenticated for
    now.

    Accepts a session id from either the cookie (the browser dashboard's
    own flow, unchanged) or an `Authorization: Bearer` header
    (038_Mobile_API's addition for clients that can't rely on cookie
    persistence) — the cookie wins if a caller somehow sends both,
    otherwise whichever is present is used. Both name-check against the
    exact same `AdminAuthService.validate()`, so a session issued via one
    transport works identically through the other."""
    service: AdminAuthService = request.app.state.admin_auth_service
    session_id = chintu_admin_session or extract_bearer_token(request.headers.get("authorization"))
    if not service.validate(session_id):
        raise HTTPException(status_code=401, detail="Admin session required")


def get_current_user_optional(
    request: Request,
    chintu_user_session: str | None = Cookie(default=None),
    service: UserAuthService = Depends(get_user_auth_service),
) -> User | None:
    """`None` for a missing, unknown, or expired session — never raises.
    Used where a route's behavior should *adapt* to an active profile
    without *requiring* one (037_User_Profiles) — currently just
    `GET /api/v1/settings`, which layers the current user's personal
    overrides on top of the household defaults when one is present, and
    behaves exactly as it did before this feature otherwise. Accepts
    either the cookie or a bearer token, same dual-transport support
    `require_admin_session`/`require_user_session` already give."""
    session_id = chintu_user_session or extract_bearer_token(request.headers.get("authorization"))
    return service.get_current_user(session_id)


def get_current_websocket_user(
    websocket: WebSocket,
    chintu_user_session: str | None = Cookie(default=None),
    db: Session = Depends(get_db),
) -> User | None:
    """The WebSocket-handshake counterpart to `get_current_user_optional`
    (`052_Cloud_Voice_Endpoints`, `052e`) — used by
    `app/api/v1/endpoints/conversation.py`'s `/ws/conversation` route to
    resolve whether a connection requesting a private voice session
    (`CapabilityReport.wants_private`) actually has an authenticated
    household member behind it. `None` for a missing, unknown, or expired
    session — never raises, same "adapt without requiring" posture
    `get_current_user_optional` already established for `GET /settings`.

    Takes `WebSocket`, not `Request`, and builds its own `UserAuthService`
    inline rather than depending on `get_user_auth_service` — that
    provider's own signature takes `Request` for `request.app.state.
    user_session_store`, and FastAPI's dependency injection does not
    resolve a `Request`-typed parameter inside a WebSocket route (the two
    share a common `HTTPConnection` base at the ASGI level, but are
    distinct types FastAPI's DI treats separately). `websocket.app.state`
    reaches the exact same `app.state.user_session_store` singleton
    either way."""
    sessions: InMemorySessionStore[int] = websocket.app.state.user_session_store
    service = UserAuthService(UserRepository(db), sessions)
    return service.get_current_user(chintu_user_session)


def require_user_session(
    request: Request,
    chintu_user_session: str | None = Cookie(default=None),
    service: UserAuthService = Depends(get_user_auth_service),
) -> User:
    """Gate for every route that needs to act *as* a specific household
    member (037_User_Profiles) — `PATCH`/`DELETE /api/v1/users/me`,
    `PUT /api/v1/users/me/settings`. `401` for a missing, unknown, or
    expired session, indistinguishable from each other, the same
    "nothing about *why* it failed is leaked" principle
    `require_admin_session` already established. Unlike that gate, this
    one returns the resolved `User` itself (not just validating a bool)
    so a route handler can read `current_user.id` directly."""
    session_id = chintu_user_session or extract_bearer_token(request.headers.get("authorization"))
    user = service.get_current_user(session_id)
    if user is None:
        raise HTTPException(status_code=401, detail="User session required")
    return user


def get_secrets_service(request: Request, db: Session = Depends(get_db)) -> SecretsService:
    """The first service in this app combining a per-request DB
    dependency (like every other `get_*_service` here) with a startup-
    constructed singleton (`app.state.secret_encryptor` — cheap and
    stateless, so it's safe to reuse across every request, the same
    reasoning app/main.py already applies to `app.state.calendar_service`'s
    provider). Reads the encryptor via `request.app.state` rather than
    capturing it once at import time so tests can swap it after
    `create_app()` returns, the same seam
    app/api/v1/endpoints/calendar.py's `get_calendar_events` already
    relies on for `app.state.calendar_service` itself."""
    encryptor: Encryptor | None = getattr(request.app.state, "secret_encryptor", None)
    return SecretsService(SecretsRepository(db), encryptor)
