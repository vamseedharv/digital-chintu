"""Domain-level concepts for read-only calendar integration
(022_Google_Calendar) — framework-independent, no httpx/icalendar/
Pydantic coupling. See docs/features/022_Google_Calendar.md.
"""

from dataclasses import dataclass
from datetime import datetime
from typing import Protocol


@dataclass(frozen=True)
class CalendarEvent:
    """One calendar occurrence — either a genuinely single event, or one
    expanded instance of a recurring one (see
    app/core/calendar/ics_provider.py's recurrence expansion). `uid` is
    the underlying VEVENT's UID, shared by every occurrence of the same
    recurring event — not unique per `CalendarEvent` the way a DB
    surrogate key would be."""

    uid: str
    title: str
    start: datetime
    end: datetime | None
    all_day: bool
    location: str | None
    description: str | None


class CalendarProviderError(Exception):
    """Raised by a `CalendarProvider` implementation when fetching or
    parsing a calendar feed fails (network error, non-2xx response,
    malformed ICS data). Caught by `app/services/calendar_service.py`,
    never expected to escape it."""


class CalendarProvider(Protocol):
    """A pluggable calendar-feed backend — the interface
    `app/services/calendar_service.py` depends on, so tests can inject a
    fake instead of hitting a real feed URL. The only real implementation
    today is `app/core/calendar/ics_provider.py`'s `IcsCalendarProvider`.
    """

    def get_events(
        self, *, ics_url: str, start: datetime, end: datetime, max_results: int
    ) -> list[CalendarEvent]: ...
