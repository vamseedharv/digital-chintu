"""Integration tests for web search (034_Search). See
docs/features/034_Search.md. `client` (tests/conftest.py) constructs the
app with default config, so `SEARCH_PROVIDER_URL` is unset and
`app.state.search_service` starts out unconfigured — tests that need a
working provider replace it with one backed by `_FakeProvider`, which
`app/main.py`'s `_make_search_service_resolver` means both the REST
endpoint and the "search" built-in intent pick up transparently (see that
resolver's own docstring)."""

from fastapi.testclient import TestClient

from app.domain.search import SearchProviderError, SearchResult
from app.services.search_service import SearchService


class _FakeProvider:
    def __init__(self, results: list[SearchResult] | None = None, *, raises: bool = False) -> None:
        self._results = results if results is not None else []
        self._raises = raises

    def search(self, query: str, *, max_results: int) -> list[SearchResult]:
        if self._raises:
            raise SearchProviderError("boom")
        return self._results[:max_results]


def _install_fake_provider(
    client: TestClient, results: list[SearchResult] | None = None, *, raises: bool = False
) -> None:
    client.app.state.search_service = SearchService(  # type: ignore[attr-defined]
        _FakeProvider(results, raises=raises), max_results=5
    )


def test_status_reports_unavailable_when_no_provider_is_configured(client: TestClient) -> None:
    response = client.get("/api/v1/search/status")

    assert response.status_code == 200
    assert response.json() == {"available": False}


def test_status_reports_available_once_a_provider_is_configured(client: TestClient) -> None:
    _install_fake_provider(client)

    response = client.get("/api/v1/search/status")

    assert response.status_code == 200
    assert response.json() == {"available": True}


def test_search_returns_503_when_no_provider_is_configured(client: TestClient) -> None:
    response = client.post("/api/v1/search", json={"query": "python asyncio"})

    assert response.status_code == 503


def test_search_returns_results_from_the_configured_provider(client: TestClient) -> None:
    _install_fake_provider(
        client, [SearchResult(title="Asyncio docs", url="http://docs.python.org", snippet="Docs")]
    )

    response = client.post("/api/v1/search", json={"query": "python asyncio"})

    assert response.status_code == 200
    assert response.json() == {
        "query": "python asyncio",
        "results": [{"title": "Asyncio docs", "url": "http://docs.python.org", "snippet": "Docs"}],
    }


def test_search_returns_an_empty_list_when_the_provider_has_no_results(
    client: TestClient,
) -> None:
    _install_fake_provider(client, [])

    response = client.post("/api/v1/search", json={"query": "asdkfjhaslkdjfh"})

    assert response.status_code == 200
    assert response.json()["results"] == []


def test_search_returns_503_when_the_provider_fails(client: TestClient) -> None:
    _install_fake_provider(client, raises=True)

    response = client.post("/api/v1/search", json={"query": "python asyncio"})

    assert response.status_code == 503


def test_search_rejects_a_blank_query(client: TestClient) -> None:
    response = client.post("/api/v1/search", json={"query": "   "})

    assert response.status_code == 422


def test_search_rejects_an_overly_long_query(client: TestClient) -> None:
    response = client.post("/api/v1/search", json={"query": "x" * 201})

    assert response.status_code == 422


def test_openapi_schema_documents_the_search_endpoints(client: TestClient) -> None:
    response = client.get("/openapi.json")

    assert response.status_code == 200
    paths = response.json()["paths"]
    assert "get" in paths["/api/v1/search/status"]
    assert "post" in paths["/api/v1/search"]


def test_the_search_intent_uses_the_same_search_service_the_rest_api_swapped_in(
    client: TestClient,
) -> None:
    # Proves 034's own deliverable — "intent handler registration with
    # 015" — end to end: swapping app.state.search_service (as the REST
    # endpoint above does) is picked up by the already-registered "search"
    # built-in intent too, via the same resolver (see
    # app/main.py's _make_search_service_resolver).
    _install_fake_provider(
        client,
        [SearchResult(title="Asyncio docs", url="http://docs.python.org", snippet="Docs")],
    )

    response = client.post("/api/v1/intent/route", json={"text": "search for python asyncio"})

    assert response.status_code == 200
    body = response.json()
    assert body["recognized"] is True
    assert body["intent"] == "search"
    assert body["response"] == "Top result for 'python asyncio': Asyncio docs — Docs"


def test_the_search_intent_reports_not_configured_by_default(client: TestClient) -> None:
    response = client.post("/api/v1/intent/route", json={"text": "search for python asyncio"})

    assert response.status_code == 200
    body = response.json()
    assert body["recognized"] is True
    assert "isn't configured" in body["response"]
