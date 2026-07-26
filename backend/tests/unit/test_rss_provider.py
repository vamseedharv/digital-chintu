from collections.abc import Callable
from datetime import UTC, datetime

import httpx
import pytest

from app.core.news.rss_provider import RssNewsProvider
from app.domain.news import NewsProviderError

_RSS_FEED = b"""<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0">
<channel>
<title>Example News</title>
<link>https://example.com</link>
<description>Example feed</description>
<item>
<title>First headline</title>
<link>https://example.com/first</link>
<description>Summary of first headline</description>
<pubDate>Sun, 01 Feb 2026 12:00:00 GMT</pubDate>
</item>
<item>
<title>Second headline</title>
<link>https://example.com/second</link>
<pubDate>Sun, 01 Feb 2026 09:00:00 GMT</pubDate>
</item>
</channel>
</rss>
"""

_ATOM_FEED = b"""<?xml version="1.0" encoding="UTF-8"?>
<feed xmlns="http://www.w3.org/2005/Atom">
<title>Example Atom Feed</title>
<link href="https://example.com"/>
<entry>
<title>Atom headline</title>
<link href="https://example.com/atom-headline"/>
<updated>2026-02-01T12:00:00Z</updated>
<summary>Atom summary</summary>
</entry>
</feed>
"""

_NO_LINK_ITEM_FEED = b"""<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0">
<channel>
<title>Example News</title>
<item>
<title>Has a link</title>
<link>https://example.com/has-link</link>
</item>
<item>
<title>No link at all</title>
</item>
</channel>
</rss>
"""

_NO_TITLE_ITEM_FEED = b"""<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0">
<channel>
<title>Example News</title>
<item>
<link>https://example.com/no-title</link>
</item>
</channel>
</rss>
"""

_MALFORMED_FEED = b"this is not xml at all"


def _provider(
    handler: Callable[[httpx.Request], httpx.Response], *, timeout_seconds: float = 5.0
) -> RssNewsProvider:
    transport = httpx.MockTransport(handler)
    return RssNewsProvider(timeout_seconds=timeout_seconds, transport=transport)


def _handler_returning(content: bytes) -> Callable[[httpx.Request], httpx.Response]:
    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, content=content)

    return handler


def test_returns_headlines_from_an_rss_2_feed() -> None:
    provider = _provider(_handler_returning(_RSS_FEED))

    headlines = provider.get_headlines(feed_url="https://example.com/feed.xml", max_results=20)

    assert len(headlines) == 2
    assert headlines[0].title == "First headline"
    assert headlines[0].link == "https://example.com/first"
    assert headlines[0].summary == "Summary of first headline"
    assert headlines[0].source == "Example News"
    assert headlines[0].published_at == datetime(2026, 2, 1, 12, 0, tzinfo=UTC)


def test_returns_headlines_from_an_atom_feed() -> None:
    provider = _provider(_handler_returning(_ATOM_FEED))

    headlines = provider.get_headlines(feed_url="https://example.com/feed.atom", max_results=20)

    assert len(headlines) == 1
    assert headlines[0].title == "Atom headline"
    assert headlines[0].link == "https://example.com/atom-headline"
    assert headlines[0].summary == "Atom summary"
    assert headlines[0].published_at == datetime(2026, 2, 1, 12, 0, tzinfo=UTC)


def test_skips_entries_with_no_link() -> None:
    provider = _provider(_handler_returning(_NO_LINK_ITEM_FEED))

    headlines = provider.get_headlines(feed_url="https://example.com/feed.xml", max_results=20)

    assert len(headlines) == 1
    assert headlines[0].title == "Has a link"


def test_falls_back_to_untitled_when_an_entry_has_no_title() -> None:
    provider = _provider(_handler_returning(_NO_TITLE_ITEM_FEED))

    headlines = provider.get_headlines(feed_url="https://example.com/feed.xml", max_results=20)

    assert len(headlines) == 1
    assert headlines[0].title == "Untitled"
    assert headlines[0].link == "https://example.com/no-title"


def test_truncates_to_the_requested_max_results() -> None:
    provider = _provider(_handler_returning(_RSS_FEED))

    headlines = provider.get_headlines(feed_url="https://example.com/feed.xml", max_results=1)

    assert len(headlines) == 1
    assert headlines[0].title == "First headline"


def test_raises_provider_error_on_completely_malformed_content() -> None:
    provider = _provider(_handler_returning(_MALFORMED_FEED))

    with pytest.raises(NewsProviderError, match="Failed to parse feed"):
        provider.get_headlines(feed_url="https://example.com/feed.xml", max_results=20)


def test_raises_provider_error_on_404() -> None:
    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(404)

    provider = _provider(handler)

    with pytest.raises(NewsProviderError, match="Failed to fetch news feed"):
        provider.get_headlines(feed_url="https://example.com/feed.xml", max_results=20)


def test_raises_provider_error_on_network_failure() -> None:
    def handler(_request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("boom")

    provider = _provider(handler)

    with pytest.raises(NewsProviderError, match="Failed to fetch news feed"):
        provider.get_headlines(feed_url="https://example.com/feed.xml", max_results=20)


def test_follows_redirects() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/old-location":
            return httpx.Response(302, headers={"Location": "https://example.com/feed.xml"})
        return httpx.Response(200, content=_RSS_FEED)

    provider = _provider(handler)

    headlines = provider.get_headlines(
        feed_url="https://example.com/old-location", max_results=20
    )

    assert len(headlines) == 2
