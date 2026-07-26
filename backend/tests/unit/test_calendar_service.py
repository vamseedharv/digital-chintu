from datetime import UTC, datetime

import pytest

from app.domain.calendar import CalendarEvent, CalendarProviderError
from app.services.calendar_service import CalendarService, CalendarUnavailable

_EVENT = CalendarEvent(
    uid="e1",
    title="Design review",
    start=datetime(2026, 2, 1, 14, 0, tzinfo=UTC),
    end=datetime(2026, 2, 1, 15, 0, tzinfo=UTC),
    all_day=False,
    location=None,
    description=None,
)


class _FakeProvider:
    def __init__(self, events: list[CalendarEvent] | None = None, *, raises: bool = False) -> None:
        self._events = events if events is not None else []
        self._raises = raises
        self.last_call: dict[str, object] | None = None

    def get_events(
        self, *, ics_url: str, start: datetime, end: datetime, max_results: int
    ) -> list[CalendarEvent]:
        self.last_call = {
            "ics_url": ics_url,
            "start": start,
            "end": end,
            "max_results": max_results,
        }
        if self._raises:
            raise CalendarProviderError("boom")
        return self._events


def _service(
    provider: _FakeProvider, *, lookahead_days: int = 14, max_events: int = 10
) -> CalendarService:
    return CalendarService(provider, lookahead_days=lookahead_days, max_events=max_events)


def test_get_upcoming_events_returns_the_providers_events() -> None:
    provider = _FakeProvider([_EVENT])
    service = _service(provider)

    events = service.get_upcoming_events("https://example.com/cal.ics")

    assert events == [_EVENT]


def test_get_upcoming_events_passes_the_configured_lookahead_and_max_results() -> None:
    provider = _FakeProvider([])
    service = _service(provider, lookahead_days=7, max_events=3)

    service.get_upcoming_events("https://example.com/cal.ics")

    assert provider.last_call is not None
    assert provider.last_call["ics_url"] == "https://example.com/cal.ics"
    assert provider.last_call["max_results"] == 3
    start = provider.last_call["start"]
    end = provider.last_call["end"]
    assert isinstance(start, datetime)
    assert isinstance(end, datetime)
    assert (end - start).days == 7


def test_get_upcoming_events_raises_when_ics_url_is_none() -> None:
    service = _service(_FakeProvider([]))

    with pytest.raises(CalendarUnavailable, match="isn't configured"):
        service.get_upcoming_events(None)


def test_get_upcoming_events_raises_when_ics_url_is_blank() -> None:
    service = _service(_FakeProvider([]))

    with pytest.raises(CalendarUnavailable, match="isn't configured"):
        service.get_upcoming_events("   ")


def test_get_upcoming_events_raises_calendar_unavailable_when_the_provider_fails() -> None:
    provider = _FakeProvider(raises=True)
    service = _service(provider)

    with pytest.raises(CalendarUnavailable, match="Calendar feed failed"):
        service.get_upcoming_events("https://example.com/cal.ics")


def test_get_upcoming_events_strips_the_ics_url_before_passing_it_on() -> None:
    provider = _FakeProvider([])
    service = _service(provider)

    service.get_upcoming_events("  https://example.com/cal.ics  ")

    assert provider.last_call is not None
    assert provider.last_call["ics_url"] == "https://example.com/cal.ics"
