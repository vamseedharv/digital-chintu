"""Domain-level concepts for alarms (018_Alarms) — framework-independent,
no SQLAlchemy/Pydantic coupling. See docs/architecture/03_DATABASE_DESIGN.md
and docs/features/018_Alarms.md.

Alarms differ from reminders (017_Reminders) in a fundamental way, not
just a bigger feature set: a reminder is a single absolute point in time
(correctly stored/compared in UTC), while an alarm is a *recurring
wall-clock time* ("7:00 AM every weekday") — the household's own local
time, not a UTC instant. This app has no per-user timezone concept
(037_User_Profiles is unstarted, same limitation 017_Reminders' own docs
note), and unlike reminders, alarms don't need one: a self-hosted
assistant like this one runs on hardware physically local to the
household, so the *server/device's own system-local clock* is the
correct, and only sensible, reference for "what time is it right now" —
exactly what a physical alarm clock does. `datetime.now()` (naive,
no tzinfo) is used deliberately throughout this module for that reason,
never `datetime.now(UTC)`.

This choice also resolves the DST-transition requirement for free: Python's
`datetime.now()` on a correctly-configured OS already reflects the local
wall clock, including jumping over a skipped "spring forward" hour and
repeating a "fall back" hour — `is_alarm_due()` only has to reason about
plain wall-clock comparisons, not timezone arithmetic. See its own
docstring for exactly how each DST edge case is handled.
"""

from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from enum import StrEnum


class Weekday(StrEnum):
    """One day of the week, in an alarm's recurrence set. String-valued
    (not IntEnum) so it serializes directly as a friendly REST API value
    (see app/api/v1/endpoints/alarms.py) — the app has no other use for
    weekday numbers."""

    MONDAY = "monday"
    TUESDAY = "tuesday"
    WEDNESDAY = "wednesday"
    THURSDAY = "thursday"
    FRIDAY = "friday"
    SATURDAY = "saturday"
    SUNDAY = "sunday"


_ISO_WEEKDAY_TO_WEEKDAY: dict[int, Weekday] = {
    1: Weekday.MONDAY,
    2: Weekday.TUESDAY,
    3: Weekday.WEDNESDAY,
    4: Weekday.THURSDAY,
    5: Weekday.FRIDAY,
    6: Weekday.SATURDAY,
    7: Weekday.SUNDAY,
}


def weekday_of(moment: datetime | date) -> Weekday:
    """The `Weekday` that `moment` (any local wall-clock date/datetime)
    falls on, per `date.isoweekday()` (1=Monday..7=Sunday)."""
    return _ISO_WEEKDAY_TO_WEEKDAY[moment.isoweekday()]


@dataclass(frozen=True)
class Alarm:
    """One recurring alarm. `days_of_week` must be non-empty — an alarm
    with no enabled days would never fire, which is never a useful state
    (see AlarmService.create_alarm's validation); a genuinely one-time
    wake-up belongs to 017_Reminders instead, not this feature.
    `last_fired_at` tracks only the *date* an occurrence already fired
    (see `is_alarm_due`'s docstring) — reusing `enabled` (a whole-alarm
    on/off toggle, like a phone's alarm switch) is deliberately a
    separate concept from `days_of_week` (which days it's scheduled on).
    """

    id: int
    label: str
    time_of_day: time
    days_of_week: frozenset[Weekday]
    enabled: bool
    last_fired_at: datetime | None
    created_at: datetime
    updated_at: datetime


def is_alarm_due(alarm: Alarm, *, now: datetime, grace_period: timedelta) -> bool:
    """Whether `alarm` should fire at `now` (server/device local wall-clock
    time — see this module's own docstring for why no timezone is
    involved). An alarm is due when: it's enabled, today's weekday is in
    its recurrence set, it hasn't already fired *today*, and `now` is at
    or past its scheduled time but still within `grace_period` of it.

    The grace window exists so a backend outage spanning the scheduled
    time doesn't cause the alarm to ring hours late once the process
    comes back up — unlike a reminder (which should still notify however
    late), a missed alarm is simply missed, same as a physical alarm
    clock: it only rings at its scheduled moment, not whenever someone
    next looks at it.

    DST handling falls out of this logic without any special-casing:
    - "Spring forward" (a wall-clock hour is skipped entirely): if
      `time_of_day` falls inside the skipped hour, `now` jumps straight
      over it and the due window `[scheduled, scheduled + grace_period)`
      is never entered — the alarm is correctly skipped for that one day
      (the same well-known behavior most physical/OS alarm clocks have).
    - "Fall back" (a wall-clock hour repeats): if `time_of_day` falls
      inside the repeated hour, the *first* pass through it fires the
      alarm and sets `last_fired_at` to that moment; the second pass,
      later the same calendar date, is correctly suppressed by the
      `last_fired_at.date() == now.date()` check below, since both
      passes share the same date despite the clock repeating.
    """
    if not alarm.enabled:
        return False
    if weekday_of(now) not in alarm.days_of_week:
        return False
    if alarm.last_fired_at is not None and alarm.last_fired_at.date() == now.date():
        return False
    scheduled = datetime.combine(now.date(), alarm.time_of_day)
    return scheduled <= now < scheduled + grace_period
