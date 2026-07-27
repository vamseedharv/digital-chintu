"""Domain-level concepts for YouTube search (026_YouTube) — framework-
independent, no httpx/Pydantic coupling. See docs/features/026_YouTube.md.
"""

from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True)
class VideoResult:
    """A single video returned by a `YouTubeProvider.search()` call."""

    video_id: str
    title: str
    channel_title: str
    thumbnail_url: str
    published_at: str


class YouTubeProviderError(Exception):
    """Raised by a `YouTubeProvider` implementation when a search request
    fails (network error, bad response, invalid API key, daily quota
    exceeded). Caught by app/services/youtube_service.py, never expected
    to escape it."""


class YouTubeProvider(Protocol):
    """A pluggable YouTube search backend — the interface
    app/services/youtube_service.py depends on, so tests can inject a
    fake instead of hitting the real API. The only real implementation
    today is app/core/youtube/youtube_data_api_provider.py's
    `YouTubeDataApiProvider`."""

    def search(self, query: str, *, api_key: str, max_results: int) -> list[VideoResult]: ...
