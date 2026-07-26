"""Integration tests for read-only Google Calendar integration
(022_Google_Calendar). See docs/features/022_Google_Calendar.md. `client`
(tests/conftest.py) constructs the app with default config, so no calendar
feed is configured and `app.state.calendar_service` starts out wrapping a
real `IcsCalendarProvider` that's never actually called unless a URL is
set. Tests that need real events PATCH `google_calendar_ics_url` via the
Settings API (the actual mechanism a caller uses, unlike `034_Search`'s
env-only `SEARCH_PROVIDER_URL`) and swap `app.state.calendar_service` for
one backed by `_FakeProvider`, mirroring `test_search_api.py`'s pattern.
"""

from datetime import UTC, datetime

from fastapi.testclient import TestClient

from app.domain.calendar import CalendarEvent, CalendarProviderError
from app.services.calendar_service import CalendarService

_EVENT = CalendarEvent(
    uid="e1",
    title="Design review",
    start=datetime(2026, 2, 1, 14, 0, tzinfo=UTC),
    end=datetime(2026, 2, 1, 15, 0, tzinfo=UTC),
    all_day=False,
    location="Room 1",
    description="Quarterly design review",
)


class _FakeProvider:
    def __init__(self, events: list[CalendarEvent] | None = None, *, raises: bool = False) -> None:
        self._events = events if events is not None else []
        self._raises = raises

    def get_events(
        self, *, ics_url: str, start: datetime, end: datetime, max_results: int
    ) -> list[CalendarEvent]:
        if self._raises:
            raise CalendarProviderError("boom")
        return self._events[:max_results]


def _install_fake_provider(
    client: TestClient, events: list[CalendarEvent] | None = None, *, raises: bool = False
) -> None:
    client.app.state.calendar_service = CalendarService(  # type: ignore[attr-defined]
        _FakeProvider(events, raises=raises), lookahead_days=14, max_events=10
    )


def _configure_ics_url(client: TestClient, url: str = "https://example.com/cal.ics") -> None:
    response = client.patch("/api/v1/settings", json={"google_calendar_ics_url": url})
    assert response.status_code == 200


def test_status_reports_unavailable_when_no_feed_is_configured(client: TestClient) -> None:
    response = client.get("/api/v1/calendar/status")

    assert response.status_code == 200
    assert response.json() == {"available": False}


def test_status_reports_available_once_a_feed_url_is_configured(client: TestClient) -> None:
    _configure_ics_url(client)

    response = client.get("/api/v1/calendar/status")

    assert response.status_code == 200
    assert response.json() == {"available": True}


def test_events_returns_503_when_no_feed_is_configured(client: TestClient) -> None:
    response = client.get("/api/v1/calendar/events")

    assert response.status_code == 503


def test_events_returns_events_from_the_configured_feed(client: TestClient) -> None:
    _configure_ics_url(client)
    _install_fake_provider(client, [_EVENT])

    response = client.get("/api/v1/calendar/events")

    assert response.status_code == 200
    assert response.json() == {
        "events": [
            {
                "uid": "e1",
                "title": "Design review",
                "start": "2026-02-01T14:00:00Z",
                "end": "2026-02-01T15:00:00Z",
                "all_day": False,
                "location": "Room 1",
                "description": "Quarterly design review",
            }
        ]
    }


def test_events_returns_an_empty_list_when_the_feed_has_no_events(client: TestClient) -> None:
    _configure_ics_url(client)
    _install_fake_provider(client, [])

    response = client.get("/api/v1/calendar/events")

    assert response.status_code == 200
    assert response.json()["events"] == []


def test_events_returns_503_when_the_provider_fails(client: TestClient) -> None:
    _configure_ics_url(client)
    _install_fake_provider(client, raises=True)

    response = client.get("/api/v1/calendar/events")

    assert response.status_code == 503


def test_openapi_schema_documents_the_calendar_endpoints(client: TestClient) -> None:
    response = client.get("/openapi.json")

    assert response.status_code == 200
    paths = response.json()["paths"]
    assert "get" in paths["/api/v1/calendar/status"]
    assert "get" in paths["/api/v1/calendar/events"]
