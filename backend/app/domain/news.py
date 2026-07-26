"""Domain-level concepts for a dashboard headline feed (024_News) —
framework-independent, no httpx/feedparser/Pydantic coupling. See
docs/features/024_News.md.
"""

from dataclasses import dataclass
from datetime import datetime
from typing import Protocol


@dataclass(frozen=True)
class NewsHeadline:
    """One entry from a configured RSS/Atom feed."""

    title: str
    link: str
    published_at: datetime | None
    source: str | None
    summary: str | None


class NewsProviderError(Exception):
    """Raised by a `NewsProvider` implementation when fetching or parsing
    a feed fails outright (network error, non-2xx response, a feed body
    that couldn't be parsed as RSS/Atom at all). Caught by
    app/services/news_service.py, never expected to escape it."""


class NewsProvider(Protocol):
    """A pluggable headline-feed backend — the interface
    app/services/news_service.py depends on, so tests can inject a fake
    instead of hitting a real feed URL. The only real implementation
    today is app/core/news/rss_provider.py's `RssNewsProvider`."""

    def get_headlines(self, *, feed_url: str, max_results: int) -> list[NewsHeadline]: ...
