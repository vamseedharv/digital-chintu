from collections.abc import Callable

import httpx
import pytest

from app.core.youtube.youtube_data_api_provider import YouTubeDataApiProvider
from app.domain.youtube import YouTubeProviderError

_SEARCH_PAYLOAD = {
    "items": [
        {
            "id": {"kind": "youtube#video", "videoId": "abc123"},
            "snippet": {
                "publishedAt": "2026-01-15T10:30:00Z",
                "title": "First Video",
                "channelTitle": "Channel One",
                "thumbnails": {
                    "default": {"url": "https://i.ytimg.com/vi/abc123/default.jpg"},
                    "medium": {"url": "https://i.ytimg.com/vi/abc123/mqdefault.jpg"},
                },
            },
        },
        {
            "id": {"kind": "youtube#video", "videoId": "def456"},
            "snippet": {
                "publishedAt": "2026-01-16T11:00:00Z",
                "title": "Second Video",
                "channelTitle": "Channel Two",
                "thumbnails": {"default": {"url": "https://i.ytimg.com/vi/def456/default.jpg"}},
            },
        },
    ]
}


def _provider(
    handler: Callable[[httpx.Request], httpx.Response], *, timeout_seconds: float = 5.0
) -> YouTubeDataApiProvider:
    transport = httpx.MockTransport(handler)
    return YouTubeDataApiProvider(timeout_seconds=timeout_seconds, transport=transport)


def test_search_returns_parsed_video_results() -> None:
    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=_SEARCH_PAYLOAD)

    provider = _provider(handler)

    results = provider.search("cats", api_key="key123", max_results=10)

    assert len(results) == 2
    assert results[0].video_id == "abc123"
    assert results[0].title == "First Video"
    assert results[0].channel_title == "Channel One"
    assert results[0].thumbnail_url == "https://i.ytimg.com/vi/abc123/mqdefault.jpg"
    assert results[0].published_at == "2026-01-15T10:30:00Z"


def test_search_falls_back_to_default_thumbnail_when_medium_missing() -> None:
    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=_SEARCH_PAYLOAD)

    provider = _provider(handler)

    results = provider.search("cats", api_key="key123", max_results=10)

    assert results[1].thumbnail_url == "https://i.ytimg.com/vi/def456/default.jpg"


def test_search_sends_query_key_and_type_video_params() -> None:
    seen_params: dict[str, str] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen_params.update(dict(request.url.params))
        return httpx.Response(200, json={"items": []})

    provider = _provider(handler)

    provider.search("space cats", api_key="secret-key", max_results=5)

    assert seen_params["q"] == "space cats"
    assert seen_params["key"] == "secret-key"
    assert seen_params["type"] == "video"
    assert seen_params["part"] == "snippet"
    assert seen_params["maxResults"] == "5"


def test_search_returns_empty_list_for_no_results() -> None:
    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"items": []})

    provider = _provider(handler)

    assert provider.search("nonexistent query", api_key="key123", max_results=10) == []


def test_search_raises_provider_error_on_401_invalid_key() -> None:
    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(400, json={"error": {"code": 400, "message": "API key not valid"}})

    provider = _provider(handler)

    with pytest.raises(YouTubeProviderError, match="request failed"):
        provider.search("cats", api_key="bad-key", max_results=10)


def test_search_raises_provider_error_on_403_quota_exceeded() -> None:
    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(403, json={"error": {"code": 403, "message": "quotaExceeded"}})

    provider = _provider(handler)

    with pytest.raises(YouTubeProviderError, match="request failed"):
        provider.search("cats", api_key="key123", max_results=10)


def test_search_raises_provider_error_on_network_failure() -> None:
    def handler(_request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("boom")

    provider = _provider(handler)

    with pytest.raises(YouTubeProviderError, match="request failed"):
        provider.search("cats", api_key="key123", max_results=10)


def test_search_raises_provider_error_on_malformed_json() -> None:
    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, content=b"not json")

    provider = _provider(handler)

    with pytest.raises(YouTubeProviderError, match="request failed"):
        provider.search("cats", api_key="key123", max_results=10)


def test_search_raises_provider_error_when_items_are_missing_expected_fields() -> None:
    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"items": [{"snippet": {}}]})

    provider = _provider(handler)

    with pytest.raises(YouTubeProviderError, match="Malformed YouTube Data API response"):
        provider.search("cats", api_key="key123", max_results=10)


def test_search_falls_back_to_untitled_for_missing_title() -> None:
    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "items": [
                    {
                        "id": {"videoId": "xyz789"},
                        "snippet": {"channelTitle": "Some Channel"},
                    }
                ]
            },
        )

    provider = _provider(handler)

    results = provider.search("cats", api_key="key123", max_results=10)

    assert results[0].title == "Untitled"
    assert results[0].thumbnail_url == ""
