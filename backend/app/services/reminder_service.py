"""Business logic for reminders (017_Reminders): validates input before
persisting, and — the other half of this feature's scope — finds due
reminders and marks them fired for the scheduler's benefit
(app/core/reminders/runtime.py). See docs/features/017_Reminders.md.
"""

from datetime import UTC, datetime

from app.core.validation import validate_short_text
from app.domain.reminders import Reminder
from app.repositories.reminder_repository import ReminderRepository

_MAX_TITLE_LENGTH = 200
_MAX_DESCRIPTION_LENGTH = 2000


class ReminderService:
    def __init__(self, repository: ReminderRepository) -> None:
        self._repository = repository

    def create_reminder(
        self, *, title: str, description: str | None, remind_at: datetime
    ) -> Reminder:
        validated_title = validate_short_text(title, "title", max_length=_MAX_TITLE_LENGTH)
        validated_description = self._validate_description(description)
        validated_remind_at = self._validate_remind_at(remind_at)
        return self._repository.create(
            title=validated_title,
            description=validated_description,
            remind_at=validated_remind_at,
        )

    def get_reminder(self, reminder_id: int) -> Reminder | None:
        return self._repository.get(reminder_id)

    def list_reminders(self) -> list[Reminder]:
        return self._repository.get_all()

    def update_reminder(
        self,
        reminder_id: int,
        *,
        title: str | None = None,
        description: str | None = None,
        remind_at: datetime | None = None,
        completed: bool | None = None,
    ) -> Reminder | None:
        validated_title = (
            validate_short_text(title, "title", max_length=_MAX_TITLE_LENGTH)
            if title is not None
            else None
        )
        validated_description = (
            self._validate_description(description) if description is not None else None
        )
        validated_remind_at = self._validate_remind_at(remind_at) if remind_at is not None else None
        return self._repository.update(
            reminder_id,
            title=validated_title,
            description=validated_description,
            remind_at=validated_remind_at,
            completed=completed,
        )

    def delete_reminder(self, reminder_id: int) -> bool:
        return self._repository.delete(reminder_id)

    def pop_due_reminders(self, *, now: datetime | None = None) -> list[Reminder]:
        """Finds due, unfired, incomplete reminders and marks each fired
        *before* returning them — see docs/features/017_Reminders.md's
        "Delivery semantics" for why fired-then-notify (rather than
        notify-then-mark-fired) is the safer ordering: a notification-
        sink failure risks a missed reminder, never a duplicate one."""
        current_time = now if now is not None else datetime.now(UTC)
        due = self._repository.get_due(now=current_time)
        fired: list[Reminder] = []
        for reminder in due:
            updated = self._repository.mark_fired(reminder.id, fired_at=current_time)
            if updated is not None:
                fired.append(updated)
        return fired

    @staticmethod
    def _validate_description(description: str | None) -> str | None:
        if description is None:
            return None
        stripped = description.strip()
        if len(stripped) > _MAX_DESCRIPTION_LENGTH:
            raise ValueError(f"description must be {_MAX_DESCRIPTION_LENGTH} characters or fewer")
        return stripped

    @staticmethod
    def _validate_remind_at(remind_at: datetime) -> datetime:
        """Requires a timezone-aware value and normalizes it to UTC —
        defense-in-depth alongside the API layer's own identical check
        (app/api/v1/endpoints/reminders.py), so calling this service
        directly (bypassing the API) can't silently store an ambiguous
        naive datetime that would compare incorrectly against
        `pop_due_reminders`'s own UTC-aware `now`."""
        if remind_at.tzinfo is None:
            raise ValueError(
                "remind_at must include a timezone offset (e.g. end with 'Z' or '+00:00')"
            )
        return remind_at.astimezone(UTC)
