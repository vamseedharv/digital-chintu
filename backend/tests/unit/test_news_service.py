from datetime import UTC, datetime

import pytest

from app.domain.news import NewsHeadline, NewsProviderError
from app.services.news_service import NewsService, NewsUnavailable

_HEADLINE = NewsHeadline(
    title="Headline",
    link="https://example.com/headline",
    published_at=datetime(2026, 2, 1, tzinfo=UTC),
    source="Example News",
    summary=None,
)


class _FakeProvider:
    def __init__(
        self, headlines: list[NewsHeadline] | None = None, *, raises: bool = False
    ) -> None:
        self._headlines = headlines if headlines is not None else []
        self._raises = raises
        self.last_call: dict[str, object] | None = None

    def get_headlines(self, *, feed_url: str, max_results: int) -> list[NewsHeadline]:
        self.last_call = {"feed_url": feed_url, "max_results": max_results}
        if self._raises:
            raise NewsProviderError("boom")
        return self._headlines


def _service(provider: _FakeProvider, *, max_headlines: int = 10) -> NewsService:
    return NewsService(provider, max_headlines=max_headlines)


def test_get_headlines_returns_the_providers_headlines() -> None:
    provider = _FakeProvider([_HEADLINE])
    service = _service(provider)

    headlines = service.get_headlines("https://example.com/feed.xml")

    assert headlines == [_HEADLINE]


def test_get_headlines_passes_the_configured_max_headlines() -> None:
    provider = _FakeProvider([])
    service = _service(provider, max_headlines=3)

    service.get_headlines("https://example.com/feed.xml")

    assert provider.last_call is not None
    assert provider.last_call["feed_url"] == "https://example.com/feed.xml"
    assert provider.last_call["max_results"] == 3


def test_get_headlines_raises_when_feed_url_is_none() -> None:
    service = _service(_FakeProvider([]))

    with pytest.raises(NewsUnavailable, match="isn't configured"):
        service.get_headlines(None)


def test_get_headlines_raises_when_feed_url_is_blank() -> None:
    service = _service(_FakeProvider([]))

    with pytest.raises(NewsUnavailable, match="isn't configured"):
        service.get_headlines("   ")


def test_get_headlines_raises_news_unavailable_when_the_provider_fails() -> None:
    provider = _FakeProvider(raises=True)
    service = _service(provider)

    with pytest.raises(NewsUnavailable, match="News feed failed"):
        service.get_headlines("https://example.com/feed.xml")


def test_get_headlines_strips_the_feed_url_before_passing_it_on() -> None:
    provider = _FakeProvider([])
    service = _service(provider)

    service.get_headlines("  https://example.com/feed.xml  ")

    assert provider.last_call is not None
    assert provider.last_call["feed_url"] == "https://example.com/feed.xml"
