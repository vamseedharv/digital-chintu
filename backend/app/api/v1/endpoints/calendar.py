"""Read-only Google Calendar integration (022_Google_Calendar): a status
endpoint plus the upcoming-events list, exposed over HTTP for the
dashboard's Calendar widget. Mirrors `search.py`'s status+action split
and its `SearchUnavailable` -> `503` pattern. See
docs/features/022_Google_Calendar.md.
"""

from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel

from app.api.v1.deps import get_settings_service
from app.domain.calendar import CalendarEvent
from app.services.calendar_service import CalendarService, CalendarUnavailable
from app.services.settings_service import SettingsService

router = APIRouter()


class CalendarStatusResponse(BaseModel):
    available: bool


class CalendarEventResponse(BaseModel):
    uid: str
    title: str
    start: datetime
    end: datetime | None
    all_day: bool
    location: str | None
    description: str | None


class CalendarEventListResponse(BaseModel):
    events: list[CalendarEventResponse]


def _to_response(event: CalendarEvent) -> CalendarEventResponse:
    return CalendarEventResponse(
        uid=event.uid,
        title=event.title,
        start=event.start,
        end=event.end,
        all_day=event.all_day,
        location=event.location,
        description=event.description,
    )


@router.get("/calendar/status", response_model=CalendarStatusResponse)
def get_calendar_status(
    settings_service: SettingsService = Depends(get_settings_service),
) -> CalendarStatusResponse:
    """Whether a calendar feed URL is *configured* — not a live fetch
    (mirrors `search.py`'s own status endpoint, and
    `WakeWordRuntime.status`'s "report without probing the real thing"
    precedent)."""
    effective = settings_service.get_effective_settings()
    return CalendarStatusResponse(available=bool(effective.google_calendar_ics_url))


@router.get("/calendar/events", response_model=CalendarEventListResponse)
def get_calendar_events(
    request: Request,
    settings_service: SettingsService = Depends(get_settings_service),
) -> CalendarEventListResponse:
    effective = settings_service.get_effective_settings()
    calendar_service: CalendarService = request.app.state.calendar_service
    try:
        events = calendar_service.get_upcoming_events(effective.google_calendar_ics_url)
    except CalendarUnavailable as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    return CalendarEventListResponse(events=[_to_response(e) for e in events])
