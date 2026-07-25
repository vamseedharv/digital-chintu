import asyncio
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import datetime, timedelta

import pytest
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from sqlalchemy.orm import Session

from app.core.alarms.runtime import AlarmRuntime
from app.domain.alarms import Weekday, weekday_of
from app.domain.notifications import Notification
from app.repositories.alarm_repository import AlarmRepository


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
    check_interval_seconds: float = 15.0,
    grace_period_seconds: float = 300.0,
) -> AlarmRuntime:
    @contextmanager
    def get_db_session() -> Iterator[Session]:
        yield db_session

    return AlarmRuntime(
        scheduler=scheduler if scheduler is not None else AsyncIOScheduler(),
        get_db_session=get_db_session,
        notification_sink=(
            notification_sink if notification_sink is not None else _FakeNotificationSink()
        ),
        check_interval_seconds=check_interval_seconds,
        grace_period_seconds=grace_period_seconds,
    )


def _recent_alarm(db_session: Session, *, seconds_ago: float = 5.0) -> None:
    recent = (datetime.now() - timedelta(seconds=seconds_ago)).replace(microsecond=0)
    AlarmRepository(db_session).create(
        label="Wake up", time_of_day=recent.time(), days_of_week=frozenset(Weekday)
    )


class TestStartStop:
    @pytest.mark.asyncio
    async def test_start_registers_the_recurring_job(self, db_session: Session) -> None:
        scheduler = AsyncIOScheduler()
        runtime = _make_runtime(db_session, scheduler=scheduler, check_interval_seconds=10.0)

        await runtime.start()

        job = scheduler.get_job("alarms-check-due")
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

        assert scheduler.get_job("alarms-check-due") is None
        assert runtime.started is False

    @pytest.mark.asyncio
    async def test_stop_without_starting_does_not_raise(self, db_session: Session) -> None:
        runtime = _make_runtime(db_session)

        await runtime.stop()

        assert runtime.started is False

    @pytest.mark.asyncio
    async def test_the_recurring_job_itself_fires_a_due_alarm(self, db_session: Session) -> None:
        """Proves the actual scheduled callback (not just
        check_due_alarms_now(), which every other test in this file calls
        directly) really is wired up — mirrors
        test_reminder_runtime.py's own equivalent test."""
        _recent_alarm(db_session)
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
        assert sink.notifications[0].title == "Wake up"


class TestCheckDueAlarmsNow:
    @pytest.mark.asyncio
    async def test_a_due_alarm_is_fired_and_notified(self, db_session: Session) -> None:
        _recent_alarm(db_session)
        sink = _FakeNotificationSink()
        runtime = _make_runtime(db_session, notification_sink=sink)

        fired = await runtime.check_due_alarms_now()

        assert len(fired) == 1
        assert fired[0].last_fired_at is not None
        assert len(sink.notifications) == 1
        assert sink.notifications[0].title == "Wake up"

    @pytest.mark.asyncio
    async def test_a_disabled_day_alarm_is_not_fired(self, db_session: Session) -> None:
        # An alarm recurring on every day *except* today is guaranteed
        # never due right now, regardless of what day it actually is.
        today = weekday_of(datetime.now())
        every_other_day = frozenset(day for day in Weekday if day != today)
        AlarmRepository(db_session).create(
            label="Never today", time_of_day=datetime.now().time(), days_of_week=every_other_day
        )
        sink = _FakeNotificationSink()
        runtime = _make_runtime(db_session, notification_sink=sink)

        fired = await runtime.check_due_alarms_now()

        assert fired == []
        assert sink.notifications == []

    @pytest.mark.asyncio
    async def test_a_raising_notification_sink_does_not_crash_the_sweep(
        self, db_session: Session
    ) -> None:
        _recent_alarm(db_session)
        runtime = _make_runtime(db_session, notification_sink=_RaisingNotificationSink())

        fired = await runtime.check_due_alarms_now()

        # Fails soft: the alarm is still marked fired (and returned) even
        # though the sink itself blew up — same fired-then-notify
        # ordering as ReminderRuntime.
        assert len(fired) == 1

    @pytest.mark.asyncio
    async def test_multiple_due_alarms_are_all_notified(self, db_session: Session) -> None:
        _recent_alarm(db_session, seconds_ago=5.0)
        recent = (datetime.now() - timedelta(seconds=5)).replace(microsecond=0)
        AlarmRepository(db_session).create(
            label="second", time_of_day=recent.time(), days_of_week=frozenset(Weekday)
        )
        sink = _FakeNotificationSink()
        runtime = _make_runtime(db_session, notification_sink=sink)

        fired = await runtime.check_due_alarms_now()

        assert len(fired) == 2
        assert len(sink.notifications) == 2
