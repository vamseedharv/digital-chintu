"""Alarms: create/list/update/delete/enable-toggle, each firing on its
recurring weekday schedule via the scheduler's due-check sweep
(app/core/alarms/runtime.py). See docs/features/018_Alarms.md.

Unlike reminders' `remind_at` (a UTC instant), `time_of_day` is a bare
local wall-clock time with no timezone offset, and `days_of_week` a
non-empty set of weekdays — see app/domain/alarms.py's module docstring
for why alarms are deliberately server/device local time throughout.
Toggling on/off is a `PATCH` with `{"enabled": false}`, the same partial-
update convention `017_Reminders`' `{"completed": true}` established.
"""

from datetime import datetime, time

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, field_validator

from app.api.v1.deps import get_alarm_service
from app.core.validation import validate_short_text
from app.domain.alarms import Alarm, Weekday
from app.services.alarm_service import AlarmService

router = APIRouter()

_MAX_LABEL_LENGTH = 200


def _validate_days_of_week(value: list[Weekday]) -> list[Weekday]:
    if not value:
        raise ValueError("days_of_week must not be empty")
    return value


class AlarmResponse(BaseModel):
    id: int
    label: str
    time_of_day: time
    days_of_week: list[Weekday]
    enabled: bool
    last_fired_at: datetime | None
    created_at: datetime
    updated_at: datetime


class AlarmListResponse(BaseModel):
    alarms: list[AlarmResponse]


class AlarmCreate(BaseModel):
    label: str
    time_of_day: time
    days_of_week: list[Weekday]
    enabled: bool = True

    @field_validator("label")
    @classmethod
    def _valid_label(cls, value: str) -> str:
        return validate_short_text(value, "label", max_length=_MAX_LABEL_LENGTH)

    @field_validator("days_of_week")
    @classmethod
    def _valid_days_of_week(cls, value: list[Weekday]) -> list[Weekday]:
        return _validate_days_of_week(value)


class AlarmUpdate(BaseModel):
    """Partial update — omitted fields are left unchanged, same
    convention `ReminderUpdate`/`SettingsUpdate` already use."""

    label: str | None = None
    time_of_day: time | None = None
    days_of_week: list[Weekday] | None = None
    enabled: bool | None = None

    @field_validator("label")
    @classmethod
    def _valid_label(cls, value: str | None) -> str | None:
        return (
            validate_short_text(value, "label", max_length=_MAX_LABEL_LENGTH)
            if value is not None
            else None
        )

    @field_validator("days_of_week")
    @classmethod
    def _valid_days_of_week(cls, value: list[Weekday] | None) -> list[Weekday] | None:
        return _validate_days_of_week(value) if value is not None else None


def _to_response(alarm: Alarm) -> AlarmResponse:
    return AlarmResponse(
        id=alarm.id,
        label=alarm.label,
        time_of_day=alarm.time_of_day,
        days_of_week=sorted(alarm.days_of_week, key=list(Weekday).index),
        enabled=alarm.enabled,
        last_fired_at=alarm.last_fired_at,
        created_at=alarm.created_at,
        updated_at=alarm.updated_at,
    )


@router.get("/alarms", response_model=AlarmListResponse)
def list_alarms(service: AlarmService = Depends(get_alarm_service)) -> AlarmListResponse:
    return AlarmListResponse(alarms=[_to_response(a) for a in service.list_alarms()])


@router.post("/alarms", response_model=AlarmResponse, status_code=201)
def create_alarm(
    body: AlarmCreate,
    service: AlarmService = Depends(get_alarm_service),
) -> AlarmResponse:
    try:
        alarm = service.create_alarm(
            label=body.label,
            time_of_day=body.time_of_day,
            days_of_week=frozenset(body.days_of_week),
            enabled=body.enabled,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return _to_response(alarm)


@router.get("/alarms/{alarm_id}", response_model=AlarmResponse)
def get_alarm(
    alarm_id: int,
    service: AlarmService = Depends(get_alarm_service),
) -> AlarmResponse:
    alarm = service.get_alarm(alarm_id)
    if alarm is None:
        raise HTTPException(status_code=404, detail=f"No alarm found with id {alarm_id}")
    return _to_response(alarm)


@router.patch("/alarms/{alarm_id}", response_model=AlarmResponse)
def update_alarm(
    alarm_id: int,
    body: AlarmUpdate,
    service: AlarmService = Depends(get_alarm_service),
) -> AlarmResponse:
    try:
        alarm = service.update_alarm(
            alarm_id,
            label=body.label,
            time_of_day=body.time_of_day,
            days_of_week=frozenset(body.days_of_week) if body.days_of_week is not None else None,
            enabled=body.enabled,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    if alarm is None:
        raise HTTPException(status_code=404, detail=f"No alarm found with id {alarm_id}")
    return _to_response(alarm)


@router.delete("/alarms/{alarm_id}", status_code=204, response_model=None)
def delete_alarm(
    alarm_id: int,
    service: AlarmService = Depends(get_alarm_service),
) -> None:
    if not service.delete_alarm(alarm_id):
        raise HTTPException(status_code=404, detail=f"No alarm found with id {alarm_id}")
