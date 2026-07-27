import pytest

from app.domain.youtube import VideoResult, YouTubeProviderError
from app.services.youtube_service import YouTubeService, YouTubeUnavailable

_RESULTS = [
    VideoResult(
        video_id="abc123",
        title="First Video",
        channel_title="Channel One",
        thumbnail_url="https://i.ytimg.com/vi/abc123/mqdefault.jpg",
        published_at="2026-01-15T10:30:00Z",
    )
]


class _FakeProvider:
    def __init__(self, results: list[VideoResult] | None = None, *, raises: bool = False) -> None:
        self._results = results if results is not None else _RESULTS
        self._raises = raises
        self.last_call: dict[str, object] | None = None

    def search(self, query: str, *, api_key: str, max_results: int) -> list[VideoResult]:
        self.last_call = {"query": query, "api_key": api_key, "max_results": max_results}
        if self._raises:
            raise YouTubeProviderError("boom")
        return self._results


def _service(provider: _FakeProvider, *, max_results: int = 10) -> YouTubeService:
    return YouTubeService(provider, max_results=max_results)


def test_search_returns_the_providers_results() -> None:
    provider = _FakeProvider(_RESULTS)
    service = _service(provider)

    results = service.search("cats", "key123")

    assert results == _RESULTS


def test_search_passes_the_configured_max_results() -> None:
    provider = _FakeProvider()
    service = _service(provider, max_results=5)

    service.search("cats", "key123")

    assert provider.last_call is not None
    assert provider.last_call["max_results"] == 5
    assert provider.last_call["query"] == "cats"
    assert provider.last_call["api_key"] == "key123"


def test_search_raises_when_api_key_is_none() -> None:
    service = _service(_FakeProvider())

    with pytest.raises(YouTubeUnavailable, match="isn't configured"):
        service.search("cats", None)


def test_search_raises_when_api_key_is_empty() -> None:
    service = _service(_FakeProvider())

    with pytest.raises(YouTubeUnavailable, match="isn't configured"):
        service.search("cats", "")


def test_search_raises_youtube_unavailable_when_the_provider_fails() -> None:
    provider = _FakeProvider(raises=True)
    service = _service(provider)

    with pytest.raises(YouTubeUnavailable, match="YouTube provider failed"):
        service.search("cats", "key123")


def test_search_strips_the_query_before_passing_it_on() -> None:
    provider = _FakeProvider()
    service = _service(provider)

    service.search("  cats  ", "key123")

    assert provider.last_call is not None
    assert provider.last_call["query"] == "cats"


def test_search_rejects_a_blank_query() -> None:
    # A blank query is a client input-validation error (a real 422 via
    # YouTubeSearchRequest's own field_validator in the real API path),
    # not a "feature unavailable" one — mirrors
    # app/services/search_service.py's own identical precedent, not
    # weather_service.py's (whose blank-location check means "not
    # configured", a genuinely different situation).
    service = _service(_FakeProvider())

    with pytest.raises(ValueError, match="query"):
        service.search("   ", "key123")
