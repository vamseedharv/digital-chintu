import asyncio
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime, timedelta

import pytest
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from sqlalchemy.orm import Session

from app.core.reminders.runtime import ReminderRuntime
from app.domain.notifications import Notification
from app.repositories.reminder_repository import ReminderRepository

_REMIND_AT = datetime(2026, 1, 1, 9, 0, tzinfo=UTC)


class _FakeNotificationSink:
    def __init__(self) -> None:
        self.notifications: list[Notification] = []

    async def notify(self, notification: Notification) -> None:
        self.notifications.append(notification)


class _RaisingNotificationSink:
    async def notify(self, notification: Notification) -> None:
        raise RuntimeError("boom")


def _make_runtime(
    db_session: Session,
    *,
    scheduler: AsyncIOScheduler | None = None,
    notification_sink: _FakeNotificationSink | _RaisingNotificationSink | None = None,
    check_interval_seconds: float = 30.0,
) -> ReminderRuntime:
    @contextmanager
    def get_db_session() -> Iterator[Session]:
        yield db_session

    return ReminderRuntime(
        scheduler=scheduler if scheduler is not None else AsyncIOScheduler(),
        get_db_session=get_db_session,
        notification_sink=(
            notification_sink if notification_sink is not None else _FakeNotificationSink()
        ),
        check_interval_seconds=check_interval_seconds,
    )


class TestStartStop:
    @pytest.mark.asyncio
    async def test_start_registers_the_recurring_job(self, db_session: Session) -> None:
        scheduler = AsyncIOScheduler()
        runtime = _make_runtime(db_session, scheduler=scheduler, check_interval_seconds=15.0)

        await runtime.start()

        job = scheduler.get_job("reminders-check-due")
        assert job is not None
        assert runtime.started is True

    @pytest.mark.asyncio
    async def test_start_twice_is_a_no_op(self, db_session: Session) -> None:
        scheduler = AsyncIOScheduler()
        runtime = _make_runtime(db_session, scheduler=scheduler)

        await runtime.start()
        await runtime.start()

        assert len(scheduler.get_jobs()) == 1

    @pytest.mark.asyncio
    async def test_stop_removes_the_job(self, db_session: Session) -> None:
        scheduler = AsyncIOScheduler()
        runtime = _make_runtime(db_session, scheduler=scheduler)
        await runtime.start()

        await runtime.stop()

        assert scheduler.get_job("reminders-check-due") is None
        assert runtime.started is False

    @pytest.mark.asyncio
    async def test_stop_without_starting_does_not_raise(self, db_session: Session) -> None:
        runtime = _make_runtime(db_session)

        await runtime.stop()

        assert runtime.started is False

    @pytest.mark.asyncio
    async def test_the_recurring_job_itself_fires_a_due_reminder(self, db_session: Session) -> None:
        """Proves the actual scheduled callback (not just
        check_due_reminders_now(), which every other test in this file
        calls directly) really is wired up — starts a real, running
        AsyncIOScheduler with a near-zero interval and waits for its
        first real tick."""
        ReminderRepository(db_session).create(
            title="Buy milk", description=None, remind_at=datetime.now(UTC) - timedelta(minutes=1)
        )
        sink = _FakeNotificationSink()
        scheduler = AsyncIOScheduler()
        runtime = _make_runtime(
            db_session, scheduler=scheduler, notification_sink=sink, check_interval_seconds=0.1
        )

        scheduler.start()
        try:
            await runtime.start()
            for _ in range(50):
                if sink.notifications:
                    break
                await asyncio.sleep(0.05)
        finally:
            scheduler.shutdown(wait=False)

        assert len(sink.notifications) == 1
        assert sink.notifications[0].title == "Buy milk"


class TestCheckDueRemindersNow:
    @pytest.mark.asyncio
    async def test_a_due_reminder_is_fired_and_notified(self, db_session: Session) -> None:
        ReminderRepository(db_session).create(
            title="Buy milk", description="2%", remind_at=datetime.now(UTC) - timedelta(minutes=1)
        )
        sink = _FakeNotificationSink()
        runtime = _make_runtime(db_session, notification_sink=sink)

        fired = await runtime.check_due_reminders_now()

        assert len(fired) == 1
        assert fired[0].fired_at is not None
        assert len(sink.notifications) == 1
        assert sink.notifications[0].title == "Buy milk"
        assert sink.notifications[0].body == "2%"

    @pytest.mark.asyncio
    async def test_a_reminder_with_no_description_notifies_an_empty_body(
        self, db_session: Session
    ) -> None:
        ReminderRepository(db_session).create(
            title="Buy milk", description=None, remind_at=datetime.now(UTC) - timedelta(minutes=1)
        )
        sink = _FakeNotificationSink()
        runtime = _make_runtime(db_session, notification_sink=sink)

        await runtime.check_due_reminders_now()

        assert sink.notifications[0].body == ""

    @pytest.mark.asyncio
    async def test_a_future_reminder_is_not_fired(self, db_session: Session) -> None:
        ReminderRepository(db_session).create(
            title="Buy milk", description=None, remind_at=datetime.now(UTC) + timedelta(days=1)
        )
        sink = _FakeNotificationSink()
        runtime = _make_runtime(db_session, notification_sink=sink)

        fired = await runtime.check_due_reminders_now()

        assert fired == []
        assert sink.notifications == []

    @pytest.mark.asyncio
    async def test_a_raising_notification_sink_does_not_crash_the_sweep(
        self, db_session: Session
    ) -> None:
        ReminderRepository(db_session).create(
            title="Buy milk", description=None, remind_at=datetime.now(UTC) - timedelta(minutes=1)
        )
        runtime = _make_runtime(db_session, notification_sink=_RaisingNotificationSink())

        fired = await runtime.check_due_reminders_now()

        # Fails soft: the reminder is still marked fired (and returned)
        # even though the sink itself blew up — see runtime's own
        # docstring on fired-then-notify ordering.
        assert len(fired) == 1

    @pytest.mark.asyncio
    async def test_multiple_due_reminders_are_all_notified(self, db_session: Session) -> None:
        repo = ReminderRepository(db_session)
        past = datetime.now(UTC) - timedelta(minutes=1)
        repo.create(title="first", description=None, remind_at=past)
        repo.create(title="second", description=None, remind_at=past)
        sink = _FakeNotificationSink()
        runtime = _make_runtime(db_session, notification_sink=sink)

        fired = await runtime.check_due_reminders_now()

        assert len(fired) == 2
        assert len(sink.notifications) == 2
