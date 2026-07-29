"""Shared FastAPI dependency providers for the v1 API."""

from fastapi import Cookie, Depends, HTTPException, Request
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.domain.secrets import Encryptor
from app.repositories.alarm_repository import AlarmRepository
from app.repositories.context_memory_repository import ContextMemoryRepository
from app.repositories.note_repository import NoteRepository
from app.repositories.notification_repository import NotificationRepository
from app.repositories.reminder_repository import ReminderRepository
from app.repositories.secrets_repository import SecretsRepository
from app.repositories.settings_repository import SettingsRepository
from app.repositories.shopping_item_repository import ShoppingItemRepository
from app.repositories.todo_repository import TodoRepository
from app.services.admin_auth_service import AdminAuthService
from app.services.alarm_service import AlarmService
from app.services.context_memory_service import ContextMemoryService
from app.services.note_service import NoteService
from app.services.notification_service import NotificationService
from app.services.reminder_service import ReminderService
from app.services.secrets_service import SecretsService
from app.services.settings_service import SettingsService
from app.services.shopping_list_service import ShoppingListService
from app.services.todo_service import TodoService


def get_settings_service(db: Session = Depends(get_db)) -> SettingsService:
    return SettingsService(SettingsRepository(db))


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


def require_admin_session(
    request: Request, chintu_admin_session: str | None = Cookie(default=None)
) -> None:
    """Gate for every protected `/api/v1/admin/*` route (048_Admin_Panel)
    — `401` for a missing, unknown, or expired session, indistinguishable
    from each other so nothing about *why* it failed is leaked to an
    unauthenticated caller. Deliberately the only auth gate anywhere in
    this app today; see docs/features/048_Admin_Panel.md's "Auth scope
    decision" for why every other endpoint stays unauthenticated for
    now."""
    service: AdminAuthService = request.app.state.admin_auth_service
    if not service.validate(chintu_admin_session):
        raise HTTPException(status_code=401, detail="Admin session required")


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
