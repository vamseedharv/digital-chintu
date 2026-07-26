"""ICS-feed-backed read-only calendar integration (022_Google_Calendar) —
fetches and parses a calendar's "secret address in iCal format" URL (or
any other RFC 5545 feed) over plain HTTP. See
docs/features/022_Google_Calendar.md's "Precondition check" for why this
is a read-only ICS feed, not OAuth: no client credentials, no token
storage, no refresh flow — just a URL, revocable by regenerating it in
Google Calendar's own sharing settings.

`transport` is injectable (defaults to `None`, meaning "use httpx's real
network transport") so tests can pass an `httpx.MockTransport` instead of
fetching a live feed — the same precedent
`app/core/search/searxng_provider.py`'s `SearxngSearchProvider` already
set for itself.

Recurrence handling: `icalendar` parses a VEVENT's raw `RRULE` property
but does not expand it into concrete occurrences — that's
`dateutil.rrule.rrulestr` doing the actual RFC 5545 recurrence math (see
pyproject.toml's dependency comment for why `dateutil` over
`recurring-ical-events`). `EXDATE` (excluded occurrence dates) is
honored by exact-datetime exclusion. `RECURRENCE-ID` overrides (a single
modified occurrence of a recurring series) are not specially merged —
in practice this still resolves correctly for the common case, since
calendar authoring tools (including Google Calendar) add a matching
`EXDATE` to the master series when a single occurrence is edited, so the
override VEVENT (parsed as its own single, non-recurring event) simply
replaces the excluded occurrence rather than duplicating it.
"""

from datetime import UTC, date, datetime, timedelta

import httpx
from dateutil.rrule import rrulestr
from icalendar import Calendar

from app.domain.calendar import CalendarEvent, CalendarProviderError


def _to_utc_datetime(value: date | datetime) -> datetime:
    if isinstance(value, datetime):
        # A "floating" (timezone-less) datetime has no tzinfo in the ICS
        # data at all — treated as already UTC, since this app has no
        # per-user timezone concept to resolve it against, and Google's
        # own ICS exports always carry a real TZID or a UTC 'Z' suffix
        # for timed events in practice.
        return value if value.tzinfo is not None else value.replace(tzinfo=UTC)
    # A bare `date` (all-day event) — midnight UTC on that date.
    return datetime(value.year, value.month, value.day, tzinfo=UTC)


def _optional_text(value: object) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    return text or None


def _extract_end(component: object, dtstart_dt: datetime) -> datetime | None:
    dtend_prop = component.get("DTEND")  # type: ignore[attr-defined]
    if dtend_prop is not None:
        return _to_utc_datetime(dtend_prop.dt)
    duration_prop = component.get("DURATION")  # type: ignore[attr-defined]
    if duration_prop is not None:
        duration: timedelta = duration_prop.dt
        return dtstart_dt + duration
    return None


def _extract_exdates(component: object) -> set[datetime]:
    exdate_prop = component.get("EXDATE")  # type: ignore[attr-defined]
    if exdate_prop is None:
        return set()
    entries = exdate_prop if isinstance(exdate_prop, list) else [exdate_prop]
    return {_to_utc_datetime(wrapped.dt) for entry in entries for wrapped in entry.dts}


class IcsCalendarProvider:
    """Implements `app.domain.calendar.CalendarProvider`."""

    def __init__(
        self,
        *,
        timeout_seconds: float = 10.0,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        self._timeout_seconds = timeout_seconds
        self._transport = transport

    def get_events(
        self, *, ics_url: str, start: datetime, end: datetime, max_results: int
    ) -> list[CalendarEvent]:
        content = self._fetch(ics_url)
        try:
            parsed = Calendar.from_ical(content)
        except ValueError as exc:
            raise CalendarProviderError(f"Failed to parse calendar feed: {exc}") from exc

        events: list[CalendarEvent] = []
        for component in parsed.walk("VEVENT"):
            events.extend(self._expand_component(component, window_start=start, window_end=end))

        events.sort(key=lambda event: event.start)
        return events[:max_results]

    def _fetch(self, ics_url: str) -> bytes:
        try:
            with httpx.Client(
                timeout=self._timeout_seconds, transport=self._transport, follow_redirects=True
            ) as client:
                response = client.get(ics_url)
                response.raise_for_status()
                return response.content
        except httpx.HTTPError as exc:
            raise CalendarProviderError(f"Failed to fetch calendar feed: {exc}") from exc

    def _expand_component(
        self, component: object, *, window_start: datetime, window_end: datetime
    ) -> list[CalendarEvent]:
        dtstart_prop = component.get("DTSTART")  # type: ignore[attr-defined]
        if dtstart_prop is None:
            return []
        raw_dtstart = dtstart_prop.dt
        all_day = not isinstance(raw_dtstart, datetime)
        dtstart_dt = _to_utc_datetime(raw_dtstart)

        end_dt = _extract_end(component, dtstart_dt)
        duration = end_dt - dtstart_dt if end_dt is not None else None

        uid = str(component.get("UID", ""))  # type: ignore[attr-defined]
        title = _optional_text(component.get("SUMMARY")) or "Untitled event"  # type: ignore[attr-defined]
        location = _optional_text(component.get("LOCATION"))  # type: ignore[attr-defined]
        description = _optional_text(component.get("DESCRIPTION"))  # type: ignore[attr-defined]
        exdates = _extract_exdates(component)

        def build(occurrence_start: datetime) -> CalendarEvent:
            occurrence_end = occurrence_start + duration if duration is not None else None
            return CalendarEvent(
                uid=uid,
                title=title,
                start=occurrence_start,
                end=occurrence_end,
                all_day=all_day,
                location=location,
                description=description,
            )

        rrule_prop = component.get("RRULE")  # type: ignore[attr-defined]
        if rrule_prop is None:
            if dtstart_dt in exdates or not (window_start <= dtstart_dt <= window_end):
                return []
            return [build(dtstart_dt)]

        try:
            rule = rrulestr(rrule_prop.to_ical().decode("utf-8"), dtstart=dtstart_dt)
        except (ValueError, TypeError):
            # A malformed RRULE on one event shouldn't take down the
            # whole feed — skip just this event, same fail-soft-per-item
            # standard the rest of this app already holds itself to.
            return []

        occurrences = rule.between(window_start, window_end, inc=True)
        return [build(occurrence) for occurrence in occurrences if occurrence not in exdates]
