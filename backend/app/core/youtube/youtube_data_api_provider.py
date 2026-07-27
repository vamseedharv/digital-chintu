"""YouTube Data API v3-backed video search (026_YouTube) — calls
Google's official `search.list` endpoint. See
docs/features/026_YouTube.md's "Provider decision" for why this (plus
the official IFrame Player API for playback, entirely client-side and
needing no backend credential at all) was chosen over yt-dlp: a
genuinely free, documented quota (10,000 units/day, a search costs 100 —
about 100 searches/day) via an official, ToS-compliant Google API,
verified against Google's own current developer documentation rather
than assumed.

`transport` is injectable (defaults to `None`, meaning "use httpx's real
network transport") so tests can pass an `httpx.MockTransport` instead of
hitting the live API — the same precedent
app/core/weather/openweathermap_provider.py/app/core/news/rss_provider.py
already set for themselves.
"""

from typing import Any, cast

import httpx

from app.domain.youtube import VideoResult, YouTubeProviderError

_BASE_URL = "https://www.googleapis.com/youtube/v3/search"


class YouTubeDataApiProvider:
    """Implements `app.domain.youtube.YouTubeProvider`."""

    def __init__(
        self,
        *,
        timeout_seconds: float = 10.0,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        self._timeout_seconds = timeout_seconds
        self._transport = transport

    def search(self, query: str, *, api_key: str, max_results: int) -> list[VideoResult]:
        try:
            with httpx.Client(timeout=self._timeout_seconds, transport=self._transport) as client:
                response = client.get(
                    _BASE_URL,
                    params={
                        "part": "snippet",
                        "q": query,
                        "type": "video",
                        "maxResults": max_results,
                        "key": api_key,
                    },
                )
                response.raise_for_status()
                payload = cast(dict[str, Any], response.json())
        except (httpx.HTTPError, ValueError) as exc:
            raise YouTubeProviderError(f"YouTube Data API request failed: {exc}") from exc

        try:
            return [self._parse_item(item) for item in payload.get("items") or []]
        except (KeyError, TypeError) as exc:
            raise YouTubeProviderError(f"Malformed YouTube Data API response: {exc}") from exc

    def _parse_item(self, item: dict[str, Any]) -> VideoResult:
        snippet = item["snippet"]
        thumbnails = snippet.get("thumbnails") or {}
        thumbnail = (
            thumbnails.get("medium") or thumbnails.get("default") or thumbnails.get("high") or {}
        )
        return VideoResult(
            video_id=item["id"]["videoId"],
            title=str(snippet.get("title") or "Untitled"),
            channel_title=str(snippet.get("channelTitle") or ""),
            thumbnail_url=str(thumbnail.get("url") or ""),
            published_at=str(snippet.get("publishedAt") or ""),
        )
