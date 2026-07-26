from collections.abc import Callable
from datetime import UTC, datetime

import httpx
import pytest

from app.core.calendar.ics_provider import IcsCalendarProvider
from app.domain.calendar import CalendarProviderError

_SINGLE_EVENT_ICS = b"""BEGIN:VCALENDAR
VERSION:2.0
PRODID:-//Test//Test//EN
BEGIN:VEVENT
UID:single-event@example.com
DTSTAMP:20260101T000000Z
DTSTART:20260201T140000Z
DTEND:20260201T150000Z
SUMMARY:Design review
LOCATION:Room 1
DESCRIPTION:Quarterly design review
END:VEVENT
END:VCALENDAR
"""

_RECURRING_EVENT_ICS = b"""BEGIN:VCALENDAR
VERSION:2.0
PRODID:-//Test//Test//EN
BEGIN:VEVENT
UID:recurring-event@example.com
DTSTAMP:20260101T000000Z
DTSTART:20260105T090000Z
DTEND:20260105T093000Z
SUMMARY:Weekly standup
RRULE:FREQ=WEEKLY;COUNT=10
EXDATE:20260119T090000Z
END:VEVENT
END:VCALENDAR
"""

_ALL_DAY_EVENT_ICS = b"""BEGIN:VCALENDAR
VERSION:2.0
PRODID:-//Test//Test//EN
BEGIN:VEVENT
UID:allday-event@example.com
DTSTAMP:20260101T000000Z
DTSTART;VALUE=DATE:20260210
DTEND;VALUE=DATE:20260211
SUMMARY:Company holiday
END:VEVENT
END:VCALENDAR
"""

_PAST_EVENT_ICS = b"""BEGIN:VCALENDAR
VERSION:2.0
PRODID:-//Test//Test//EN
BEGIN:VEVENT
UID:past-event@example.com
DTSTAMP:20260101T000000Z
DTSTART:20250101T090000Z
DTEND:20250101T093000Z
SUMMARY:Old event
END:VEVENT
END:VCALENDAR
"""

_NO_SUMMARY_ICS = b"""BEGIN:VCALENDAR
VERSION:2.0
PRODID:-//Test//Test//EN
BEGIN:VEVENT
UID:no-summary@example.com
DTSTAMP:20260101T000000Z
DTSTART:20260201T140000Z
DTEND:20260201T150000Z
END:VEVENT
END:VCALENDAR
"""

_START = datetime(2026, 1, 1, tzinfo=UTC)
_END = datetime(2026, 3, 1, tzinfo=UTC)


def _provider(
    handler: Callable[[httpx.Request], httpx.Response], *, timeout_seconds: float = 5.0
) -> IcsCalendarProvider:
    transport = httpx.MockTransport(handler)
    return IcsCalendarProvider(timeout_seconds=timeout_seconds, transport=transport)


def _handler_returning(content: bytes) -> Callable[[httpx.Request], httpx.Response]:
    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, content=content)

    return handler


def test_returns_a_single_timed_event_within_the_window() -> None:
    provider = _provider(_handler_returning(_SINGLE_EVENT_ICS))

    events = provider.get_events(
        ics_url="https://example.com/cal.ics", start=_START, end=_END, max_results=20
    )

    assert len(events) == 1
    event = events[0]
    assert event.uid == "single-event@example.com"
    assert event.title == "Design review"
    assert event.start == datetime(2026, 2, 1, 14, 0, tzinfo=UTC)
    assert event.end == datetime(2026, 2, 1, 15, 0, tzinfo=UTC)
    assert event.all_day is False
    assert event.location == "Room 1"
    assert event.description == "Quarterly design review"


def test_a_single_event_outside_the_window_is_excluded() -> None:
    provider = _provider(_handler_returning(_SINGLE_EVENT_ICS))

    events = provider.get_events(
        ics_url="https://example.com/cal.ics",
        start=datetime(2026, 3, 1, tzinfo=UTC),
        end=datetime(2026, 4, 1, tzinfo=UTC),
        max_results=20,
    )

    assert events == []


def test_a_past_event_is_excluded_from_an_upcoming_window() -> None:
    provider = _provider(_handler_returning(_PAST_EVENT_ICS))

    events = provider.get_events(
        ics_url="https://example.com/cal.ics", start=_START, end=_END, max_results=20
    )

    assert events == []


def test_a_missing_summary_falls_back_to_a_placeholder_title() -> None:
    provider = _provider(_handler_returning(_NO_SUMMARY_ICS))

    events = provider.get_events(
        ics_url="https://example.com/cal.ics", start=_START, end=_END, max_results=20
    )

    assert events[0].title == "Untitled event"


class TestRecurringEvents:
    def test_expands_a_weekly_recurrence_within_the_window(self) -> None:
        provider = _provider(_handler_returning(_RECURRING_EVENT_ICS))

        events = provider.get_events(
            ics_url="https://example.com/cal.ics", start=_START, end=_END, max_results=20
        )

        # COUNT=10 weekly from Jan 5 -> Jan5,12,19,26,Feb2,9,16,23,Mar2,Mar9.
        # Jan 19 is excluded via EXDATE; Mar 2/Mar 9 fall outside [start,end).
        starts = [e.start for e in events]
        assert starts == [
            datetime(2026, 1, 5, 9, 0, tzinfo=UTC),
            datetime(2026, 1, 12, 9, 0, tzinfo=UTC),
            datetime(2026, 1, 26, 9, 0, tzinfo=UTC),
            datetime(2026, 2, 2, 9, 0, tzinfo=UTC),
            datetime(2026, 2, 9, 9, 0, tzinfo=UTC),
            datetime(2026, 2, 16, 9, 0, tzinfo=UTC),
            datetime(2026, 2, 23, 9, 0, tzinfo=UTC),
        ]
        assert all(e.uid == "recurring-event@example.com" for e in events)
        assert all(e.title == "Weekly standup" for e in events)

    def test_each_occurrence_keeps_the_original_duration(self) -> None:
        provider = _provider(_handler_returning(_RECURRING_EVENT_ICS))

        events = provider.get_events(
            ics_url="https://example.com/cal.ics", start=_START, end=_END, max_results=20
        )

        assert events[0].end == events[0].start.replace(minute=30)

    def test_a_malformed_rrule_skips_just_that_event_not_the_whole_feed(self) -> None:
        ics = _RECURRING_EVENT_ICS.replace(b"FREQ=WEEKLY;COUNT=10", b"NOT-A-VALID-RRULE")
        provider = _provider(_handler_returning(ics))

        events = provider.get_events(
            ics_url="https://example.com/cal.ics", start=_START, end=_END, max_results=20
        )

        assert events == []


def test_an_all_day_event_is_flagged_and_spans_a_full_day() -> None:
    provider = _provider(_handler_returning(_ALL_DAY_EVENT_ICS))

    events = provider.get_events(
        ics_url="https://example.com/cal.ics", start=_START, end=_END, max_results=20
    )

    assert len(events) == 1
    event = events[0]
    assert event.all_day is True
    assert event.start == datetime(2026, 2, 10, 0, 0, tzinfo=UTC)
    assert event.end == datetime(2026, 2, 11, 0, 0, tzinfo=UTC)


def test_events_are_sorted_by_start_and_truncated_to_max_results() -> None:
    provider = _provider(_handler_returning(_RECURRING_EVENT_ICS))

    events = provider.get_events(
        ics_url="https://example.com/cal.ics", start=_START, end=_END, max_results=3
    )

    assert len(events) == 3
    assert [e.start for e in events] == sorted(e.start for e in events)


def test_raises_calendar_provider_error_on_an_http_error_status() -> None:
    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(404)

    provider = _provider(handler)

    with pytest.raises(CalendarProviderError):
        provider.get_events(
            ics_url="https://example.com/cal.ics", start=_START, end=_END, max_results=20
        )


def test_raises_calendar_provider_error_on_a_network_failure() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("connection refused", request=request)

    provider = _provider(handler)

    with pytest.raises(CalendarProviderError):
        provider.get_events(
            ics_url="https://example.com/cal.ics", start=_START, end=_END, max_results=20
        )


def test_raises_calendar_provider_error_on_malformed_ics_data() -> None:
    provider = _provider(_handler_returning(b"this is not valid ICS data at all"))

    with pytest.raises(CalendarProviderError):
        provider.get_events(
            ics_url="https://example.com/cal.ics", start=_START, end=_END, max_results=20
        )


def test_follows_redirects() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/old-location":
            return httpx.Response(302, headers={"Location": "https://example.com/cal.ics"})
        return httpx.Response(200, content=_SINGLE_EVENT_ICS)

    provider = _provider(handler)

    events = provider.get_events(
        ics_url="https://example.com/old-location", start=_START, end=_END, max_results=20
    )

    assert len(events) == 1
