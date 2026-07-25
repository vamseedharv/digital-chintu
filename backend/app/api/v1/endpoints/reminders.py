"""Reminders: create/list/update/delete/complete, each firing at a
scheduled time via the scheduler's due-check sweep
(app/core/reminders/runtime.py). See docs/features/017_Reminders.md.

"Complete" is a `PATCH` with `{"completed": true}`, not a separate
endpoint — the same partial-update shape `008_Settings`/`033_Context_
Memory` already established, rather than growing the API surface for
what's just one more field toggle.
"""

from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, field_validator

from app.api.v1.deps import get_reminder_service
from app.core.validation import validate_short_text
from app.domain.reminders import Reminder
from app.services.reminder_service import ReminderService

router = APIRouter()

_MAX_TITLE_LENGTH = 200
_MAX_DESCRIPTION_LENGTH = 2000


def _validate_remind_at(value: datetime) -> datetime:
    if value.tzinfo is None:
        raise ValueError("remind_at must include a timezone offset (e.g. end with 'Z' or '+00:00')")
    return value.astimezone(UTC)


class ReminderResponse(BaseModel):
    id: int
    title: str
    description: str | None
    remind_at: datetime
    completed: bool
    fired_at: datetime | None
    created_at: datetime
    updated_at: datetime


class ReminderListResponse(BaseModel):
    reminders: list[ReminderResponse]


class ReminderCreate(BaseModel):
    title: str
    description: str | None = None
    remind_at: datetime

    @field_validator("title")
    @classmethod
    def _valid_title(cls, value: str) -> str:
        return validate_short_text(value, "title", max_length=_MAX_TITLE_LENGTH)

    @field_validator("remind_at")
    @classmethod
    def _valid_remind_at(cls, value: datetime) -> datetime:
        return _validate_remind_at(value)


class ReminderUpdate(BaseModel):
    """Partial update — omitted fields are left unchanged, same
    convention `SettingsUpdate`/`ContextFactUpsert` already use."""

    title: str | None = None
    description: str | None = None
    remind_at: datetime | None = None
    completed: bool | None = None

    @field_validator("title")
    @classmethod
    def _valid_title(cls, value: str | None) -> str | None:
        return (
            validate_short_text(value, "title", max_length=_MAX_TITLE_LENGTH)
            if value is not None
            else None
        )

    @field_validator("remind_at")
    @classmethod
    def _valid_remind_at(cls, value: datetime | None) -> datetime | None:
        return _validate_remind_at(value) if value is not None else None


def _to_response(reminder: Reminder) -> ReminderResponse:
    return ReminderResponse(
        id=reminder.id,
        title=reminder.title,
        description=reminder.description,
        remind_at=reminder.remind_at,
        completed=reminder.completed,
        fired_at=reminder.fired_at,
        created_at=reminder.created_at,
        updated_at=reminder.updated_at,
    )


@router.get("/reminders", response_model=ReminderListResponse)
def list_reminders(
    service: ReminderService = Depends(get_reminder_service),
) -> ReminderListResponse:
    return ReminderListResponse(reminders=[_to_response(r) for r in service.list_reminders()])


@router.post("/reminders", response_model=ReminderResponse, status_code=201)
def create_reminder(
    body: ReminderCreate,
    service: ReminderService = Depends(get_reminder_service),
) -> ReminderResponse:
    try:
        reminder = service.create_reminder(
            title=body.title, description=body.description, remind_at=body.remind_at
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return _to_response(reminder)


@router.get("/reminders/{reminder_id}", response_model=ReminderResponse)
def get_reminder(
    reminder_id: int,
    service: ReminderService = Depends(get_reminder_service),
) -> ReminderResponse:
    reminder = service.get_reminder(reminder_id)
    if reminder is None:
        raise HTTPException(status_code=404, detail=f"No reminder found with id {reminder_id}")
    return _to_response(reminder)


@router.patch("/reminders/{reminder_id}", response_model=ReminderResponse)
def update_reminder(
    reminder_id: int,
    body: ReminderUpdate,
    service: ReminderService = Depends(get_reminder_service),
) -> ReminderResponse:
    try:
        reminder = service.update_reminder(
            reminder_id,
            title=body.title,
            description=body.description,
            remind_at=body.remind_at,
            completed=body.completed,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    if reminder is None:
        raise HTTPException(status_code=404, detail=f"No reminder found with id {reminder_id}")
    return _to_response(reminder)


@router.delete("/reminders/{reminder_id}", status_code=204, response_model=None)
def delete_reminder(
    reminder_id: int,
    service: ReminderService = Depends(get_reminder_service),
) -> None:
    if not service.delete_reminder(reminder_id):
        raise HTTPException(status_code=404, detail=f"No reminder found with id {reminder_id}")
