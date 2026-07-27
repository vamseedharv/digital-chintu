"""Registers the reminders due-check as a recurring APScheduler job — the
scheduler's first real job (wired since `001_Project_Setup`, idle ever
since; see BACKLOG.md's "Before Phase 4" item). See
docs/features/017_Reminders.md.

Poll-based, not one APScheduler job per reminder: a single recurring job
queries the reminders table for anything due, unfired, and not
completed. This is what makes "persistence survives a restart" trivial
to prove: the scheduled time lives in the `reminders` table (a real DB
row), not in APScheduler's own in-memory job list, so a fresh process
simply rediscovers due reminders on its very first sweep after
restart — no need for APScheduler's own persistent jobstore (e.g.
`SQLAlchemyJobStore`), which would be a heavier, separate piece of
infrastructure to get the same restart-survival guarantee this
already-durable table gives for free."""

import logging
from collections.abc import Callable
from contextlib import AbstractContextManager

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from sqlalchemy.orm import Session

from app.domain.notifications import Notification, NotificationSink
from app.domain.reminders import Reminder
from app.repositories.reminder_repository import ReminderRepository
from app.services.reminder_service import ReminderService

logger = logging.getLogger(__name__)

_JOB_ID = "reminders-check-due"


class ReminderRuntime:
    """`get_db_session` is a callable returning a context manager yielding
    a `Session` — resolved fresh on every sweep (see `app/main.py`'s
    `_make_db_session_factory`), the same "resolve fresh, don't cache"
    precedent `_make_app_name_resolver` already established, so a test
    swapping the installed `get_db` override after `create_app()` is
    still respected on the very next scheduled tick."""

    def __init__(
        self,
        *,
        scheduler: AsyncIOScheduler,
        get_db_session: Callable[[], AbstractContextManager[Session]],
        notification_sink: NotificationSink,
        check_interval_seconds: float,
    ) -> None:
        self._scheduler = scheduler
        self._get_db_session = get_db_session
        self._notification_sink = notification_sink
        self._check_interval_seconds = check_interval_seconds
        self._started = False

    @property
    def started(self) -> bool:
        return self._started

    async def start(self) -> None:
        if self._started:
            return
        self._scheduler.add_job(
            self._check_due_reminders,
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

    async def check_due_reminders_now(self) -> list[Reminder]:
        """Runs one sweep immediately — what the recurring job calls
        internally, and what tests/manual QA call directly rather than
        waiting for a real interval to elapse."""
        with self._get_db_session() as db:
            service = ReminderService(ReminderRepository(db))
            fired = service.pop_due_reminders()

        for reminder in fired:
            try:
                await self._notification_sink.notify(
                    Notification(
                        title=reminder.title,
                        body=reminder.description or "",
                        source="reminder",
                    )
                )
            except Exception:
                logger.exception(
                    "Notification sink failed for reminder %s ('%s')",
                    reminder.id,
                    reminder.title,
                )
        return fired

    async def _check_due_reminders(self) -> None:
        await self.check_due_reminders_now()
