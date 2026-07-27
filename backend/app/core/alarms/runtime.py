"""Registers the alarms due-check as a second recurring APScheduler job,
alongside 017_Reminders' own (`reminders-check-due`) — both share the
same underlying scheduler instance (app/core/scheduler.py) and the same
`NotificationSink` interface (app/domain/notifications.py), per
018_Alarms' own scope instruction to share infrastructure rather than
duplicate it. Each still registers its own job, though: alarms' weekday-
recurrence-with-grace-window due-check (app/domain/alarms.py's
`is_alarm_due`) is genuinely different domain logic from reminders' plain
"remind_at <= now" comparison, so folding them into one shared job/query
would be forcing a false equivalence, not avoiding real duplication. See
docs/features/018_Alarms.md.
"""

import logging
from collections.abc import Callable
from contextlib import AbstractContextManager

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from sqlalchemy.orm import Session

from app.domain.alarms import Alarm
from app.domain.notifications import Notification, NotificationSink
from app.repositories.alarm_repository import AlarmRepository
from app.services.alarm_service import AlarmService

logger = logging.getLogger(__name__)

_JOB_ID = "alarms-check-due"


class AlarmRuntime:
    """`get_db_session` is resolved fresh on every sweep — same "resolve
    fresh, don't cache" precedent as `ReminderRuntime` (see its own
    docstring)."""

    def __init__(
        self,
        *,
        scheduler: AsyncIOScheduler,
        get_db_session: Callable[[], AbstractContextManager[Session]],
        notification_sink: NotificationSink,
        check_interval_seconds: float,
        grace_period_seconds: float,
    ) -> None:
        self._scheduler = scheduler
        self._get_db_session = get_db_session
        self._notification_sink = notification_sink
        self._check_interval_seconds = check_interval_seconds
        self._grace_period_seconds = grace_period_seconds
        self._started = False

    @property
    def started(self) -> bool:
        return self._started

    async def start(self) -> None:
        if self._started:
            return
        self._scheduler.add_job(
            self._check_due_alarms,
            trigger="interval",
            seconds=self._check_interval_seconds,
            id=_JOB_ID,
            replace_existing=True,
        )
        self._started = True

    async def stop(self) -> None:
        if self._started:
            if self._scheduler.get_job(_JOB_ID) is not None:
                self._scheduler.remove_job(_JOB_ID)
            self._started = False

    async def check_due_alarms_now(self) -> list[Alarm]:
        """Runs one sweep immediately — what the recurring job calls
        internally, and what tests/manual QA call directly rather than
        waiting for a real interval to elapse."""
        with self._get_db_session() as db:
            service = AlarmService(
                AlarmRepository(db), grace_period_seconds=self._grace_period_seconds
            )
            fired = service.pop_due_alarms()

        for alarm in fired:
            try:
                await self._notification_sink.notify(
                    Notification(
                        title=alarm.label,
                        body=alarm.time_of_day.strftime("%I:%M %p"),
                        source="alarm",
                    )
                )
            except Exception:
                logger.exception(
                    "Notification sink failed for alarm %s ('%s')", alarm.id, alarm.label
                )
        return fired

    async def _check_due_alarms(self) -> None:
        await self.check_due_alarms_now()
