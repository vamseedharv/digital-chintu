"""Business logic for the dashboard headline feed (024_News): validates
the configured feed URL, delegates to a pluggable `NewsProvider`, and
turns "not configured" or "the provider failed" into a single
`NewsUnavailable` a caller (the REST endpoint) can catch and react to
however fits its own context — mirrors
app/services/calendar_service.py's `CalendarUnavailable` shape,
including its "the feed URL is a per-request, DB-backed input, not held
by this service" split: `news_feed_url` is a Setting that can change
between one call and the next (see app/api/v1/endpoints/news.py).
"""

import logging

from app.core.validation import validate_short_text
from app.domain.news import NewsHeadline, NewsProvider, NewsProviderError

logger = logging.getLogger(__name__)

_MAX_FEED_URL_LENGTH = 500


class NewsUnavailable(Exception):
    """No feed is configured, or the configured one failed to fetch/
    parse. Always fails soft — never raised past this module without
    being deliberately caught by a caller."""


class NewsService:
    def __init__(self, provider: NewsProvider, *, max_headlines: int) -> None:
        self._provider = provider
        self._max_headlines = max_headlines

    def get_headlines(self, feed_url: str | None) -> list[NewsHeadline]:
        if not feed_url or not feed_url.strip():
            raise NewsUnavailable(
                "News isn't configured — add an RSS/Atom feed URL in Settings."
            )
        validated_url = validate_short_text(feed_url, "feed_url", max_length=_MAX_FEED_URL_LENGTH)
        try:
            return self._provider.get_headlines(
                feed_url=validated_url, max_results=self._max_headlines
            )
        except NewsProviderError as exc:
            logger.exception("News provider failed")
            raise NewsUnavailable(f"News feed failed: {exc}") from exc
