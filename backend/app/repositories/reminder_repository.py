"""Data access for the reminders table — plain reads/writes/deletes, no
business rules (validation lives in app/services/reminder_service.py,
mirroring settings_repository.py's own split).

SQLite has no native timezone-aware datetime type: SQLAlchemy's plain
`DateTime` column round-trips a value we stored as UTC-aware back out as
*naive* (tzinfo silently dropped) — a pre-existing quirk of every
`DateTime` column in this app (`SettingModel.updated_at`,
`ContextFactModel.created_at`/`updated_at`), just never visible before
since nothing previously compared one of those timestamps for exact
equality. It doesn't affect correctness of the `remind_at <= now`
comparison in `get_due()` below (SQLAlchemy's SQLite bind-parameter
processing strips tzinfo from the bound `now` the same way it strips it
from the stored column, so both sides compare consistently) — but it
does mean a value read back out of the DB needs its UTC tzinfo
re-attached before being handed to the rest of the app (e.g. so
`ReminderResponse.remind_at` serializes as a real UTC ISO timestamp, not
an ambiguous naive one). `_ensure_utc` does exactly that: every reminder
timestamp is *always* stored as UTC (enforced by
`ReminderService`/`app/api/v1/endpoints/reminders.py`'s own validation),
so re-labelling a naive value as UTC on the way out is correct, not a
guess."""

from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import ReminderModel
from app.domain.reminders import Reminder


def _ensure_utc(value: datetime) -> datetime:
    return value if value.tzinfo is not None else value.replace(tzinfo=UTC)


def _to_domain(model: ReminderModel) -> Reminder:
    return Reminder(
        id=model.id,
        title=model.title,
        description=model.description,
        remind_at=_ensure_utc(model.remind_at),
        completed=model.completed,
        fired_at=_ensure_utc(model.fired_at) if model.fired_at is not None else None,
        created_at=_ensure_utc(model.created_at),
        updated_at=_ensure_utc(model.updated_at),
    )


class ReminderRepository:
    def __init__(self, db: Session) -> None:
        self._db = db

    def create(self, *, title: str, description: str | None, remind_at: datetime) -> Reminder:
        model = ReminderModel(title=title, description=description, remind_at=remind_at)
        self._db.add(model)
        self._db.commit()
        return _to_domain(model)

    def get(self, reminder_id: int) -> Reminder | None:
        model = self._db.get(ReminderModel, reminder_id)
        return _to_domain(model) if model is not None else None

    def get_all(self) -> list[Reminder]:
        rows = (
            self._db.execute(select(ReminderModel).order_by(ReminderModel.remind_at))
            .scalars()
            .all()
        )
        return [_to_domain(row) for row in rows]

    def update(
        self,
        reminder_id: int,
        *,
        title: str | None = None,
        description: str | None = None,
        remind_at: datetime | None = None,
        completed: bool | None = None,
    ) -> Reminder | None:
        model = self._db.get(ReminderModel, reminder_id)
        if model is None:
            return None
        if title is not None:
            model.title = title
        if description is not None:
            model.description = description
        if remind_at is not None:
            model.remind_at = remind_at
        if completed is not None:
            model.completed = completed
        self._db.commit()
        return _to_domain(model)

    def delete(self, reminder_id: int) -> bool:
        model = self._db.get(ReminderModel, reminder_id)
        if model is None:
            return False
        self._db.delete(model)
        self._db.commit()
        return True

    def get_due(self, *, now: datetime) -> list[Reminder]:
        rows = (
            self._db.execute(
                select(ReminderModel)
                .where(
                    ReminderModel.remind_at <= now,
                    ReminderModel.fired_at.is_(None),
                    ReminderModel.completed.is_(False),
                )
                .order_by(ReminderModel.remind_at)
            )
            .scalars()
            .all()
        )
        return [_to_domain(row) for row in rows]

    def mark_fired(self, reminder_id: int, *, fired_at: datetime) -> Reminder | None:
        model = self._db.get(ReminderModel, reminder_id)
        if model is None:
            return None
        model.fired_at = fired_at
        self._db.commit()
        return _to_domain(model)
