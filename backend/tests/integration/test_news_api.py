"""Integration tests for the dashboard headline feed (024_News). See
docs/features/024_News.md. `client` (tests/conftest.py) constructs the
app with default config, so no feed is configured and
`app.state.news_service` starts out wrapping a real `RssNewsProvider`
that's never actually called unless a feed URL is set. Tests that need
real headlines PATCH `news_feed_url` via the Settings API (the actual
mechanism a caller uses) and swap `app.state.news_service` for one backed
by `_FakeProvider`, mirroring test_calendar_api.py's pattern.
"""

from datetime import UTC, datetime

from fastapi.testclient import TestClient

from app.domain.news import NewsHeadline, NewsProviderError
from app.services.news_service import NewsService

_HEADLINE = NewsHeadline(
    title="Headline",
    link="https://example.com/headline",
    published_at=datetime(2026, 2, 1, 14, 0, tzinfo=UTC),
    source="Example News",
    summary="A short summary",
)


class _FakeProvider:
    def __init__(
        self, headlines: list[NewsHeadline] | None = None, *, raises: bool = False
    ) -> None:
        self._headlines = headlines if headlines is not None else []
        self._raises = raises

    def get_headlines(self, *, feed_url: str, max_results: int) -> list[NewsHeadline]:
        if self._raises:
            raise NewsProviderError("boom")
        return self._headlines[:max_results]


def _install_fake_provider(
    client: TestClient, headlines: list[NewsHeadline] | None = None, *, raises: bool = False
) -> None:
    client.app.state.news_service = NewsService(  # type: ignore[attr-defined]
        _FakeProvider(headlines, raises=raises), max_headlines=10
    )


def _configure_feed_url(client: TestClient, url: str = "https://example.com/feed.xml") -> None:
    response = client.patch("/api/v1/settings", json={"news_feed_url": url})
    assert response.status_code == 200


def test_status_reports_unavailable_when_no_feed_is_configured(client: TestClient) -> None:
    response = client.get("/api/v1/news/status")

    assert response.status_code == 200
    assert response.json() == {"available": False}


def test_status_reports_available_once_a_feed_url_is_configured(client: TestClient) -> None:
    _configure_feed_url(client)

    response = client.get("/api/v1/news/status")

    assert response.status_code == 200
    assert response.json() == {"available": True}


def test_headlines_returns_503_when_no_feed_is_configured(client: TestClient) -> None:
    response = client.get("/api/v1/news/headlines")

    assert response.status_code == 503


def test_headlines_returns_headlines_from_the_configured_feed(client: TestClient) -> None:
    _configure_feed_url(client)
    _install_fake_provider(client, [_HEADLINE])

    response = client.get("/api/v1/news/headlines")

    assert response.status_code == 200
    assert response.json() == {
        "headlines": [
            {
                "title": "Headline",
                "link": "https://example.com/headline",
                "published_at": "2026-02-01T14:00:00Z",
                "source": "Example News",
                "summary": "A short summary",
            }
        ]
    }


def test_headlines_returns_an_empty_list_when_the_feed_has_no_entries(client: TestClient) -> None:
    _configure_feed_url(client)
    _install_fake_provider(client, [])

    response = client.get("/api/v1/news/headlines")

    assert response.status_code == 200
    assert response.json()["headlines"] == []


def test_headlines_returns_503_when_the_provider_fails(client: TestClient) -> None:
    _configure_feed_url(client)
    _install_fake_provider(client, raises=True)

    response = client.get("/api/v1/news/headlines")

    assert response.status_code == 503


def test_openapi_schema_documents_the_news_endpoints(client: TestClient) -> None:
    response = client.get("/openapi.json")

    assert response.status_code == 200
    paths = response.json()["paths"]
    assert "get" in paths["/api/v1/news/status"]
    assert "get" in paths["/api/v1/news/headlines"]
