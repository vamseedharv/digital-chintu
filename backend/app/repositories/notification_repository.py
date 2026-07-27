"""Data access for the notifications table — plain reads/writes/deletes,
no business rules (validation/retention policy lives in
app/services/notification_service.py, mirroring every other repository/
service split in this app, e.g. reminder_repository.py/reminder_service.py).
"""

from datetime import UTC, datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db.models import NotificationModel
from app.domain.notifications import NotificationRecord


def _ensure_utc(value: datetime) -> datetime:
    return value if value.tzinfo is not None else value.replace(tzinfo=UTC)


def _to_domain(model: NotificationModel) -> NotificationRecord:
    return NotificationRecord(
        id=model.id,
        title=model.title,
        body=model.body,
        source=model.source,
        created_at=_ensure_utc(model.created_at),
        read_at=_ensure_utc(model.read_at) if model.read_at is not None else None,
    )


class NotificationRepository:
    def __init__(self, db: Session) -> None:
        self._db = db

    def create(self, *, title: str, body: str, source: str) -> NotificationRecord:
        model = NotificationModel(title=title, body=body, source=source)
        self._db.add(model)
        self._db.commit()
        return _to_domain(model)

    def get(self, notification_id: int) -> NotificationRecord | None:
        model = self._db.get(NotificationModel, notification_id)
        return _to_domain(model) if model is not None else None

    def get_all(self) -> list[NotificationRecord]:
        rows = (
            self._db.execute(
                select(NotificationModel).order_by(
                    NotificationModel.created_at.desc(), NotificationModel.id.desc()
                )
            )
            .scalars()
            .all()
        )
        return [_to_domain(row) for row in rows]

    def count_unread(self) -> int:
        return self._db.execute(
            select(func.count())
            .select_from(NotificationModel)
            .where(NotificationModel.read_at.is_(None))
        ).scalar_one()

    def mark_read(
        self, notification_id: int, *, read_at: datetime | None
    ) -> NotificationRecord | None:
        """`read_at=None` marks the notification unread again — a
        symmetric operation, the same "partial-update field toggle" shape
        `ReminderModel.completed` already established, just nullable in
        both directions here instead of a plain bool."""
        model = self._db.get(NotificationModel, notification_id)
        if model is None:
            return None
        model.read_at = read_at
        self._db.commit()
        return _to_domain(model)

    def mark_all_read(self, *, read_at: datetime) -> int:
        rows = (
            self._db.execute(
                select(NotificationModel).where(NotificationModel.read_at.is_(None))
            )
            .scalars()
            .all()
        )
        for row in rows:
            row.read_at = read_at
        self._db.commit()
        return len(rows)

    def delete(self, notification_id: int) -> bool:
        model = self._db.get(NotificationModel, notification_id)
        if model is None:
            return False
        self._db.delete(model)
        self._db.commit()
        return True

    def delete_all(self) -> None:
        for row in self._db.execute(select(NotificationModel)).scalars().all():
            self._db.delete(row)
        self._db.commit()

    def prune(self, *, keep: int) -> int:
        """Deletes the oldest notifications beyond the most recent `keep`
        — bounds unbounded history growth (unlike reminders/todos/etc.,
        which stay small "by household scale" alone, notifications
        accumulate over time with no natural cap). Returns the number of
        rows deleted."""
        rows = (
            self._db.execute(
                select(NotificationModel).order_by(
                    NotificationModel.created_at.desc(), NotificationModel.id.desc()
                )
            )
            .scalars()
            .all()
        )
        excess = rows[keep:]
        for row in excess:
            self._db.delete(row)
        if excess:
            self._db.commit()
        return len(excess)
