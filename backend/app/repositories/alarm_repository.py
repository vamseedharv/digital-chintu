"""Data access for the alarms table — plain reads/writes/deletes, no
business rules (validation and recurrence logic live in
app/services/alarm_service.py and app/domain/alarms.py, mirroring
reminder_repository.py's own split).

`created_at`/`updated_at` are plain bookkeeping timestamps stored as
UTC (same `_ensure_utc` SQLite-round-trip fix reminder_repository.py
documents in detail). `time_of_day`/`last_fired_at`, by contrast, are
*never* given tzinfo in the first place — see app/domain/alarms.py's
module docstring for why alarms deliberately use server/device local
wall-clock time throughout, so there's no tzinfo to lose on round-trip
and no `_ensure_utc`-style fix-up needed for them.
"""

from datetime import UTC, datetime, time

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import AlarmModel
from app.domain.alarms import Alarm, Weekday

_DAYS_SEPARATOR = ","


def _ensure_utc(value: datetime) -> datetime:
    return value if value.tzinfo is not None else value.replace(tzinfo=UTC)


def _serialize_days(days: frozenset[Weekday]) -> str:
    return _DAYS_SEPARATOR.join(sorted(day.value for day in days))


def _deserialize_days(value: str) -> frozenset[Weekday]:
    return frozenset(Weekday(day) for day in value.split(_DAYS_SEPARATOR) if day)


def _to_domain(model: AlarmModel) -> Alarm:
    return Alarm(
        id=model.id,
        label=model.label,
        time_of_day=model.time_of_day,
        days_of_week=_deserialize_days(model.days_of_week),
        enabled=model.enabled,
        last_fired_at=model.last_fired_at,
        created_at=_ensure_utc(model.created_at),
        updated_at=_ensure_utc(model.updated_at),
    )


class AlarmRepository:
    def __init__(self, db: Session) -> None:
        self._db = db

    def create(
        self,
        *,
        label: str,
        time_of_day: time,
        days_of_week: frozenset[Weekday],
        enabled: bool = True,
    ) -> Alarm:
        model = AlarmModel(
            label=label,
            time_of_day=time_of_day,
            days_of_week=_serialize_days(days_of_week),
            enabled=enabled,
        )
        self._db.add(model)
        self._db.commit()
        return _to_domain(model)

    def get(self, alarm_id: int) -> Alarm | None:
        model = self._db.get(AlarmModel, alarm_id)
        return _to_domain(model) if model is not None else None

    def get_all(self) -> list[Alarm]:
        rows = self._db.execute(select(AlarmModel).order_by(AlarmModel.time_of_day)).scalars().all()
        return [_to_domain(row) for row in rows]

    def update(
        self,
        alarm_id: int,
        *,
        label: str | None = None,
        time_of_day: time | None = None,
        days_of_week: frozenset[Weekday] | None = None,
        enabled: bool | None = None,
    ) -> Alarm | None:
        model = self._db.get(AlarmModel, alarm_id)
        if model is None:
            return None
        if label is not None:
            model.label = label
        if time_of_day is not None:
            model.time_of_day = time_of_day
        if days_of_week is not None:
            model.days_of_week = _serialize_days(days_of_week)
        if enabled is not None:
            model.enabled = enabled
        self._db.commit()
        return _to_domain(model)

    def delete(self, alarm_id: int) -> bool:
        model = self._db.get(AlarmModel, alarm_id)
        if model is None:
            return False
        self._db.delete(model)
        self._db.commit()
        return True

    def mark_fired(self, alarm_id: int, *, fired_at: datetime) -> Alarm | None:
        model = self._db.get(AlarmModel, alarm_id)
        if model is None:
            return None
        model.last_fired_at = fired_at
        self._db.commit()
        return _to_domain(model)
