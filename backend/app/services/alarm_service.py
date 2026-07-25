"""Business logic for alarms (018_Alarms): validates input before
persisting, and — the other half of this feature's scope — finds due
alarms and marks them fired for the scheduler's benefit
(app/core/alarms/runtime.py). See docs/features/018_Alarms.md.

The actual "is it due" recurrence decision (weekday matching, the DST-
safe grace window, the already-fired-today guard) is the pure
`app.domain.alarms.is_alarm_due` function — this service just fetches
every alarm (a household-scale table, full scan is fine, same reasoning
`ReminderRepository`/`SettingsRepository` already established) and
applies it, since a comma-separated `days_of_week` column plus a
grace-window comparison isn't expressible as a simple SQL WHERE clause
the way reminders' `remind_at <= now` is.
"""

from datetime import datetime, time, timedelta

from app.core.validation import validate_short_text
from app.domain.alarms import Alarm, Weekday, is_alarm_due
from app.repositories.alarm_repository import AlarmRepository

_MAX_LABEL_LENGTH = 200
_DEFAULT_GRACE_PERIOD_SECONDS = 300.0


class AlarmService:
    def __init__(
        self,
        repository: AlarmRepository,
        *,
        grace_period_seconds: float = _DEFAULT_GRACE_PERIOD_SECONDS,
    ) -> None:
        self._repository = repository
        self._grace_period = timedelta(seconds=grace_period_seconds)

    def create_alarm(
        self,
        *,
        label: str,
        time_of_day: time,
        days_of_week: frozenset[Weekday],
        enabled: bool = True,
    ) -> Alarm:
        validated_label = validate_short_text(label, "label", max_length=_MAX_LABEL_LENGTH)
        validated_days = self._validate_days_of_week(days_of_week)
        return self._repository.create(
            label=validated_label,
            time_of_day=time_of_day,
            days_of_week=validated_days,
            enabled=enabled,
        )

    def get_alarm(self, alarm_id: int) -> Alarm | None:
        return self._repository.get(alarm_id)

    def list_alarms(self) -> list[Alarm]:
        return self._repository.get_all()

    def update_alarm(
        self,
        alarm_id: int,
        *,
        label: str | None = None,
        time_of_day: time | None = None,
        days_of_week: frozenset[Weekday] | None = None,
        enabled: bool | None = None,
    ) -> Alarm | None:
        validated_label = (
            validate_short_text(label, "label", max_length=_MAX_LABEL_LENGTH)
            if label is not None
            else None
        )
        validated_days = (
            self._validate_days_of_week(days_of_week) if days_of_week is not None else None
        )
        return self._repository.update(
            alarm_id,
            label=validated_label,
            time_of_day=time_of_day,
            days_of_week=validated_days,
            enabled=enabled,
        )

    def delete_alarm(self, alarm_id: int) -> bool:
        return self._repository.delete(alarm_id)

    def pop_due_alarms(self, *, now: datetime | None = None) -> list[Alarm]:
        """Finds alarms due right now and marks each fired *before*
        returning them — same fired-then-notify ordering (and the same
        reasoning) as `ReminderService.pop_due_reminders`: a notification-
        sink failure risks a missed alarm, never a duplicate one.

        `now` is server/device *local* wall-clock time (no tzinfo) — see
        app/domain/alarms.py's module docstring; deliberately not
        `datetime.now(UTC)` the way reminders' own sweep uses.
        """
        current_time = now if now is not None else datetime.now()
        fired: list[Alarm] = []
        for alarm in self._repository.get_all():
            if is_alarm_due(alarm, now=current_time, grace_period=self._grace_period):
                updated = self._repository.mark_fired(alarm.id, fired_at=current_time)
                if updated is not None:
                    fired.append(updated)
        return fired

    @staticmethod
    def _validate_days_of_week(days_of_week: frozenset[Weekday]) -> frozenset[Weekday]:
        if not days_of_week:
            raise ValueError(
                "days_of_week must not be empty — an alarm needs at least one enabled day "
                "(for a one-time reminder instead, see /api/v1/reminders)"
            )
        return days_of_week
