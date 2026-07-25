from collections.abc import Callable

import httpx
import pytest

from app.core.search.searxng_provider import SearxngSearchProvider
from app.domain.search import SearchProviderError, SearchResult


def _provider(
    handler: Callable[[httpx.Request], httpx.Response], *, timeout_seconds: float = 5.0
) -> SearxngSearchProvider:
    transport = httpx.MockTransport(handler)
    return SearxngSearchProvider(
        base_url="http://searxng.local", timeout_seconds=timeout_seconds, transport=transport
    )


def test_search_returns_parsed_results() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/search"
        assert request.url.params["q"] == "python asyncio"
        assert request.url.params["format"] == "json"
        return httpx.Response(
            200,
            json={
                "results": [
                    {"title": "A", "url": "http://a.example", "content": "snippet a"},
                    {"title": "B", "url": "http://b.example", "content": "snippet b"},
                ]
            },
        )

    provider = _provider(handler)

    results = provider.search("python asyncio", max_results=5)

    assert results == [
        SearchResult(title="A", url="http://a.example", snippet="snippet a"),
        SearchResult(title="B", url="http://b.example", snippet="snippet b"),
    ]


def test_search_respects_max_results() -> None:
    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "results": [
                    {"title": f"R{i}", "url": f"http://{i}.example", "content": ""}
                    for i in range(10)
                ]
            },
        )

    provider = _provider(handler)

    results = provider.search("anything", max_results=3)

    assert len(results) == 3


def test_search_handles_missing_fields_gracefully() -> None:
    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"results": [{}]})

    provider = _provider(handler)

    results = provider.search("anything", max_results=5)

    assert results == [SearchResult(title="", url="", snippet="")]


def test_search_returns_an_empty_list_when_the_provider_has_no_results() -> None:
    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"results": []})

    provider = _provider(handler)

    assert provider.search("anything", max_results=5) == []


def test_search_raises_search_provider_error_on_an_http_error_status() -> None:
    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(500)

    provider = _provider(handler)

    with pytest.raises(SearchProviderError):
        provider.search("anything", max_results=5)


def test_search_raises_search_provider_error_on_a_network_failure() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("connection refused", request=request)

    provider = _provider(handler)

    with pytest.raises(SearchProviderError):
        provider.search("anything", max_results=5)


def test_search_raises_search_provider_error_on_invalid_json() -> None:
    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, text="not json")

    provider = _provider(handler)

    with pytest.raises(SearchProviderError):
        provider.search("anything", max_results=5)


def test_base_url_trailing_slash_is_stripped() -> None:
    seen_paths = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen_paths.append(request.url.path)
        return httpx.Response(200, json={"results": []})

    transport = httpx.MockTransport(handler)
    provider = SearxngSearchProvider(
        base_url="http://searxng.local/", timeout_seconds=5.0, transport=transport
    )

    provider.search("anything", max_results=5)

    assert seen_paths == ["/search"]
