"""RSS/Atom-backed headline feed (024_News) — fetches a configured feed
URL over plain HTTP and parses it with `feedparser` (BSD-2-Clause, pure
Python, the de facto standard RSS/Atom parser — handles the many
real-world quirks/malformed variants feeds ship with far more robustly
than hand-rolling XML parsing would, the same "use a well-vetted library
over a hand-rolled parser" reasoning `022_Google_Calendar` applied to
`icalendar`). See docs/features/024_News.md's "Provider decision" for
why a user-supplied RSS/Atom feed was chosen over any specific paid/
keyed news API: it needs no API key, no account, no rate-limited tier —
an operator points this at whatever feed they already trust (a
newspaper's own RSS feed, an aggregator, etc.), the same "bring your own
feed" shape `022_Google_Calendar` already established for a calendar URL.

`transport` is injectable (defaults to `None`, meaning "use httpx's real
network transport") so tests can pass an `httpx.MockTransport` instead of
fetching a live feed — the same precedent
app/core/calendar/ics_provider.py/app/core/search/searxng_provider.py
already set for themselves. Fetching is deliberately done via `httpx`
(not feedparser's own bundled URL-fetching, which has no clean way to
inject a fake transport or a per-call timeout consistent with the rest
of this app) — `feedparser.parse()` is only ever given already-fetched
bytes here, mirroring `IcsCalendarProvider`'s own fetch-then-parse split.
"""

from calendar import timegm
from datetime import UTC, datetime
from time import struct_time
from typing import Any

import feedparser
import httpx

from app.domain.news import NewsHeadline, NewsProviderError


def _to_utc_datetime(parsed_time: struct_time | None) -> datetime | None:
    # feedparser normalizes every date field it can parse to a UTC
    # `time.struct_time` — `timegm` (unlike `time.mktime`) treats the
    # struct as UTC rather than local time, so this doesn't quietly
    # apply a spurious timezone offset.
    if parsed_time is None:
        return None
    return datetime.fromtimestamp(timegm(parsed_time), tz=UTC)


class RssNewsProvider:
    """Implements `app.domain.news.NewsProvider`."""

    def __init__(
        self,
        *,
        timeout_seconds: float = 10.0,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        self._timeout_seconds = timeout_seconds
        self._transport = transport

    def get_headlines(self, *, feed_url: str, max_results: int) -> list[NewsHeadline]:
        content = self._fetch(feed_url)
        parsed = feedparser.parse(content)

        entries: list[dict[str, Any]] = list(parsed.get("entries") or [])
        if not entries and parsed.get("bozo"):
            raise NewsProviderError(
                f"Failed to parse feed: {parsed.get('bozo_exception') or 'malformed feed'}"
            )

        feed_title = (parsed.get("feed") or {}).get("title")
        headlines: list[NewsHeadline] = []
        for entry in entries:
            link = entry.get("link")
            if not link:
                # Not actionable — a headline with nothing to click
                # through to isn't useful on this dashboard tile.
                continue
            published = _to_utc_datetime(
                entry.get("published_parsed") or entry.get("updated_parsed")
            )
            headlines.append(
                NewsHeadline(
                    title=str(entry.get("title") or "Untitled"),
                    link=str(link),
                    published_at=published,
                    source=str(feed_title) if feed_title else None,
                    summary=str(entry["summary"]) if entry.get("summary") else None,
                )
            )

        return headlines[:max_results]

    def _fetch(self, feed_url: str) -> bytes:
        try:
            with httpx.Client(
                timeout=self._timeout_seconds, transport=self._transport, follow_redirects=True
            ) as client:
                response = client.get(feed_url)
                response.raise_for_status()
                return response.content
        except httpx.HTTPError as exc:
            raise NewsProviderError(f"Failed to fetch news feed: {exc}") from exc
