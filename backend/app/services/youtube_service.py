"""Business logic for YouTube search (026_YouTube): validates the query,
delegates to a pluggable `YouTubeProvider`, and turns "no API key
configured" or "the provider failed" into a single `YouTubeUnavailable`
a caller (the REST endpoint) can catch and react to however fits its own
context — mirrors app/services/weather_service.py's `WeatherUnavailable`
shape, including its "the API key is a per-request, Secret-backed input,
not held by this service" split (see
app/api/v1/endpoints/youtube.py).
"""

import logging

from app.core.validation import validate_short_text
from app.domain.youtube import VideoResult, YouTubeProvider, YouTubeProviderError

logger = logging.getLogger(__name__)

_MAX_QUERY_LENGTH = 200


class YouTubeUnavailable(Exception):
    """No API key is configured, or the configured provider failed to
    respond. Always fails soft — never raised past this module without
    being deliberately caught by a caller."""


class YouTubeService:
    def __init__(self, provider: YouTubeProvider, *, max_results: int) -> None:
        self._provider = provider
        self._max_results = max_results

    def search(self, query: str, api_key: str | None) -> list[VideoResult]:
        if not api_key:
            raise YouTubeUnavailable(
                "YouTube isn't configured — add a YouTube Data API key in Settings."
            )
        validated_query = validate_short_text(query, "query", max_length=_MAX_QUERY_LENGTH)
        try:
            return self._provider.search(
                validated_query, api_key=api_key, max_results=self._max_results
            )
        except YouTubeProviderError as exc:
            logger.exception("YouTube provider failed")
            raise YouTubeUnavailable(f"YouTube provider failed: {exc}") from exc
