"""Unit tests for the pure alarm-recurrence logic (app/domain/alarms.py).
Covers the explicit "recurrence edge cases (DST transitions, disabled
days)" requirement from docs/features/018_Alarms.md — see that module's
own docstring for why these DST cases fall out of plain wall-clock
comparisons without any timezone-aware arithmetic.
"""

from datetime import datetime, time, timedelta

from app.domain.alarms import Alarm, Weekday, is_alarm_due, weekday_of

_GRACE = timedelta(minutes=5)


def _alarm(
    *,
    time_of_day: time = time(7, 0),
    days_of_week: frozenset[Weekday] = frozenset({Weekday.MONDAY}),
    enabled: bool = True,
    last_fired_at: datetime | None = None,
) -> Alarm:
    return Alarm(
        id=1,
        label="Wake up",
        time_of_day=time_of_day,
        days_of_week=days_of_week,
        enabled=enabled,
        last_fired_at=last_fired_at,
        created_at=datetime(2026, 1, 1),
        updated_at=datetime(2026, 1, 1),
    )


class TestWeekdayOf:
    def test_monday_maps_to_monday(self) -> None:
        # 2026-01-05 is a Monday.
        assert weekday_of(datetime(2026, 1, 5)) == Weekday.MONDAY

    def test_sunday_maps_to_sunday(self) -> None:
        # 2026-01-11 is a Sunday.
        assert weekday_of(datetime(2026, 1, 11)) == Weekday.SUNDAY


class TestIsAlarmDue:
    def test_due_exactly_at_the_scheduled_time(self) -> None:
        alarm = _alarm(time_of_day=time(7, 0), days_of_week=frozenset({Weekday.MONDAY}))

        assert is_alarm_due(alarm, now=datetime(2026, 1, 5, 7, 0, 0), grace_period=_GRACE) is True

    def test_due_within_the_grace_window_past_the_scheduled_time(self) -> None:
        alarm = _alarm(time_of_day=time(7, 0), days_of_week=frozenset({Weekday.MONDAY}))

        assert is_alarm_due(alarm, now=datetime(2026, 1, 5, 7, 4, 59), grace_period=_GRACE) is True

    def test_not_due_before_the_scheduled_time(self) -> None:
        alarm = _alarm(time_of_day=time(7, 0), days_of_week=frozenset({Weekday.MONDAY}))

        result = is_alarm_due(alarm, now=datetime(2026, 1, 5, 6, 59, 59), grace_period=_GRACE)
        assert result is False

    def test_not_due_once_past_the_grace_window(self) -> None:
        alarm = _alarm(time_of_day=time(7, 0), days_of_week=frozenset({Weekday.MONDAY}))

        assert is_alarm_due(alarm, now=datetime(2026, 1, 5, 7, 5, 0), grace_period=_GRACE) is False

    def test_disabled_alarm_is_never_due(self) -> None:
        alarm = _alarm(
            time_of_day=time(7, 0), days_of_week=frozenset({Weekday.MONDAY}), enabled=False
        )

        assert is_alarm_due(alarm, now=datetime(2026, 1, 5, 7, 0, 0), grace_period=_GRACE) is False

    def test_a_day_not_in_the_recurrence_set_is_never_due(self) -> None:
        # 2026-01-06 is a Tuesday; the alarm only recurs on Monday.
        alarm = _alarm(time_of_day=time(7, 0), days_of_week=frozenset({Weekday.MONDAY}))

        assert is_alarm_due(alarm, now=datetime(2026, 1, 6, 7, 0, 0), grace_period=_GRACE) is False

    def test_a_day_in_a_multi_day_recurrence_set_is_due(self) -> None:
        weekdays = frozenset(
            {Weekday.MONDAY, Weekday.TUESDAY, Weekday.WEDNESDAY, Weekday.THURSDAY, Weekday.FRIDAY}
        )
        alarm = _alarm(time_of_day=time(7, 0), days_of_week=weekdays)

        # 2026-01-10 is a Saturday — disabled day, must not fire.
        assert is_alarm_due(alarm, now=datetime(2026, 1, 10, 7, 0, 0), grace_period=_GRACE) is False
        # 2026-01-09 is a Friday — enabled day, must fire.
        assert is_alarm_due(alarm, now=datetime(2026, 1, 9, 7, 0, 0), grace_period=_GRACE) is True

    def test_already_fired_today_is_not_due_again(self) -> None:
        alarm = _alarm(
            time_of_day=time(7, 0),
            days_of_week=frozenset({Weekday.MONDAY}),
            last_fired_at=datetime(2026, 1, 5, 7, 0, 0),
        )

        assert is_alarm_due(alarm, now=datetime(2026, 1, 5, 7, 2, 0), grace_period=_GRACE) is False

    def test_fired_on_a_previous_occurrence_is_due_again_on_the_next_one(self) -> None:
        # Fired last Monday (2025-12-29) — this Monday (2026-01-05) is a
        # new occurrence and should fire again.
        alarm = _alarm(
            time_of_day=time(7, 0),
            days_of_week=frozenset({Weekday.MONDAY}),
            last_fired_at=datetime(2025, 12, 29, 7, 0, 0),
        )

        assert is_alarm_due(alarm, now=datetime(2026, 1, 5, 7, 0, 0), grace_period=_GRACE) is True


class TestDstTransitions:
    """Server/device local wall-clock time (see app/domain/alarms.py's
    module docstring) means DST correctness is really about
    `datetime.now()` already reflecting the OS's local-time jump — these
    tests simulate that jump directly via constructed `now` values rather
    than needing a real timezone-aware clock."""

    def test_an_alarm_inside_a_skipped_spring_forward_hour_never_fires_that_day(self) -> None:
        # On a "spring forward" day, wall-clock jumps from 01:59:59
        # straight to 03:00:00 — 02:00-02:59 never happens. An alarm set
        # for 02:30 should simply never become due that day.
        alarm = _alarm(time_of_day=time(2, 30), days_of_week=frozenset({Weekday.MONDAY}))

        just_before_the_jump = datetime(2026, 1, 5, 1, 59, 59)
        just_after_the_jump = datetime(2026, 1, 5, 3, 0, 0)

        assert is_alarm_due(alarm, now=just_before_the_jump, grace_period=_GRACE) is False
        assert is_alarm_due(alarm, now=just_after_the_jump, grace_period=_GRACE) is False

    def test_an_alarm_after_a_spring_forward_jump_still_fires_normally(self) -> None:
        alarm = _alarm(time_of_day=time(3, 15), days_of_week=frozenset({Weekday.MONDAY}))

        assert is_alarm_due(alarm, now=datetime(2026, 1, 5, 3, 15, 0), grace_period=_GRACE) is True

    def test_an_alarm_inside_a_repeated_fall_back_hour_fires_only_once(self) -> None:
        # On a "fall back" day, wall-clock 01:00-01:59 happens twice. An
        # alarm at 01:30 should fire on the first pass and be suppressed
        # on the second, since both share the same calendar date.
        alarm = _alarm(time_of_day=time(1, 30), days_of_week=frozenset({Weekday.MONDAY}))
        first_pass = datetime(2026, 1, 5, 1, 30, 0)

        assert is_alarm_due(alarm, now=first_pass, grace_period=_GRACE) is True

        fired_alarm = _alarm(
            time_of_day=time(1, 30),
            days_of_week=frozenset({Weekday.MONDAY}),
            last_fired_at=first_pass,
        )
        second_pass = datetime(2026, 1, 5, 1, 30, 0)  # clock repeated, same date

        assert is_alarm_due(fired_alarm, now=second_pass, grace_period=_GRACE) is False
