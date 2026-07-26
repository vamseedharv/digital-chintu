"""Business logic for read-only calendar integration (022_Google_Calendar):
resolves the lookahead window, delegates to a pluggable `CalendarProvider`,
and turns "not configured" or "the provider failed" into a single
`CalendarUnavailable` a caller (the REST endpoint) can catch and react to
however fits its own context — mirrors
`app/services/search_service.py`'s `SearchUnavailable`, raised for
multiple underlying reasons but always meaning the same thing to a
caller: "can't do this right now."
"""

import logging
from datetime import UTC, datetime, timedelta

from app.core.validation import validate_short_text
from app.domain.calendar import CalendarEvent, CalendarProvider, CalendarProviderError

logger = logging.getLogger(__name__)

_MAX_ICS_URL_LENGTH = 500


class CalendarUnavailable(Exception):
    """No calendar feed is configured, or the configured one failed to
    respond/parse. Always fails soft — never raised past this module
    without being deliberately caught by a caller."""


class CalendarService:
    def __init__(self, provider: CalendarProvider, *, lookahead_days: int, max_events: int) -> None:
        self._provider = provider
        self._lookahead_days = lookahead_days
        self._max_events = max_events

    def get_upcoming_events(self, ics_url: str | None) -> list[CalendarEvent]:
        """`ics_url` is passed in per call, not held by this service —
        unlike `SearchService`'s provider-level `SEARCH_PROVIDER_URL`
        (an env-only, deployment-wide choice), a calendar feed URL is a
        DB-overridable, per-household Setting that can change between
        one call and the next (see app/domain/settings.py). The caller
        (the REST endpoint) resolves the *current* effective setting and
        hands it here fresh each time."""
        if not ics_url or not ics_url.strip():
            raise CalendarUnavailable(
                "Google Calendar isn't configured — add your calendar's "
                "secret iCal address in Settings."
            )
        validated_url = validate_short_text(ics_url, "ics_url", max_length=_MAX_ICS_URL_LENGTH)

        now = datetime.now(UTC)
        window_end = now + timedelta(days=self._lookahead_days)
        try:
            return self._provider.get_events(
                ics_url=validated_url, start=now, end=window_end, max_results=self._max_events
            )
        except CalendarProviderError as exc:
            logger.exception("Calendar provider failed")
            raise CalendarUnavailable(f"Calendar feed failed: {exc}") from exc
