"""Shared FastAPI dependency providers for the v1 API."""

from fastapi import Depends
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.repositories.alarm_repository import AlarmRepository
from app.repositories.context_memory_repository import ContextMemoryRepository
from app.repositories.note_repository import NoteRepository
from app.repositories.reminder_repository import ReminderRepository
from app.repositories.settings_repository import SettingsRepository
from app.repositories.shopping_item_repository import ShoppingItemRepository
from app.repositories.todo_repository import TodoRepository
from app.services.alarm_service import AlarmService
from app.services.context_memory_service import ContextMemoryService
from app.services.note_service import NoteService
from app.services.reminder_service import ReminderService
from app.services.settings_service import SettingsService
from app.services.shopping_list_service import ShoppingListService
from app.services.todo_service import TodoService


def get_settings_service(db: Session = Depends(get_db)) -> SettingsService:
    return SettingsService(SettingsRepository(db))


def get_context_memory_service(db: Session = Depends(get_db)) -> ContextMemoryService:
    return ContextMemoryService(ContextMemoryRepository(db))


def get_reminder_service(db: Session = Depends(get_db)) -> ReminderService:
    return ReminderService(ReminderRepository(db))


def get_alarm_service(db: Session = Depends(get_db)) -> AlarmService:
    return AlarmService(AlarmRepository(db))


def get_todo_service(db: Session = Depends(get_db)) -> TodoService:
    return TodoService(TodoRepository(db))


def get_shopping_list_service(db: Session = Depends(get_db)) -> ShoppingListService:
    return ShoppingListService(ShoppingItemRepository(db))


def get_note_service(db: Session = Depends(get_db)) -> NoteService:
    return NoteService(NoteRepository(db))
