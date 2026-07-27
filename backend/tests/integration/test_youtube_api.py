"""Integration tests for YouTube search (026_YouTube). See
docs/features/026_YouTube.md. `client` (tests/conftest.py) constructs the
app with no `SECRET_ENCRYPTION_KEY` configured, so `GET /api/v1/youtube/
status` starts out unavailable. Tests that need real search results
install a real `FernetEncryptor` (mirroring test_secrets_api.py's own
`_install_encryptor`), set the API key via `PUT /api/v1/youtube/api-key`,
and swap `app.state.youtube_service` for one backed by `_FakeProvider` —
mirroring test_weather_api.py's exact pattern.
"""

from cryptography.fernet import Fernet
from fastapi.testclient import TestClient

from app.core.secrets.fernet_encryptor import FernetEncryptor
from app.domain.youtube import VideoResult, YouTubeProviderError
from app.services.youtube_service import YouTubeService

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

    def search(self, query: str, *, api_key: str, max_results: int) -> list[VideoResult]:
        if self._raises:
            raise YouTubeProviderError("boom")
        return self._results


def _install_fake_provider(
    client: TestClient, results: list[VideoResult] | None = None, *, raises: bool = False
) -> None:
    client.app.state.youtube_service = YouTubeService(  # type: ignore[attr-defined]
        _FakeProvider(results, raises=raises), max_results=10
    )


def _install_encryptor(client: TestClient) -> None:
    client.app.state.secret_encryptor = FernetEncryptor(  # type: ignore[attr-defined]
        Fernet.generate_key().decode("utf-8")
    )


def _configure_api_key(client: TestClient, api_key: str = "abc123") -> None:
    response = client.put("/api/v1/youtube/api-key", json={"api_key": api_key})
    assert response.status_code == 200


def test_status_reports_unavailable_when_nothing_is_configured(client: TestClient) -> None:
    response = client.get("/api/v1/youtube/status")

    assert response.status_code == 200
    assert response.json() == {"available": False}


def test_status_reports_available_once_api_key_is_configured(client: TestClient) -> None:
    _install_encryptor(client)
    _configure_api_key(client)

    response = client.get("/api/v1/youtube/status")

    assert response.json() == {"available": True}


def test_set_api_key_returns_503_when_no_encryption_key_is_configured(
    client: TestClient,
) -> None:
    response = client.put("/api/v1/youtube/api-key", json={"api_key": "abc123"})

    assert response.status_code == 503


def test_set_api_key_rejects_blank_value(client: TestClient) -> None:
    _install_encryptor(client)

    response = client.put("/api/v1/youtube/api-key", json={"api_key": "   "})

    assert response.status_code == 422


def test_delete_api_key_is_idempotent(client: TestClient) -> None:
    response = client.delete("/api/v1/youtube/api-key")

    assert response.status_code == 204


def test_delete_api_key_clears_configured_status(client: TestClient) -> None:
    _install_encryptor(client)
    _configure_api_key(client)

    response = client.delete("/api/v1/youtube/api-key")

    assert response.status_code == 204
    assert client.get("/api/v1/youtube/status").json() == {"available": False}


def test_search_returns_503_when_not_configured(client: TestClient) -> None:
    response = client.post("/api/v1/youtube/search", json={"query": "cats"})

    assert response.status_code == 503


def test_search_rejects_a_blank_query(client: TestClient) -> None:
    response = client.post("/api/v1/youtube/search", json={"query": "   "})

    assert response.status_code == 422


def test_search_returns_video_results_once_configured(client: TestClient) -> None:
    _install_encryptor(client)
    _configure_api_key(client)
    _install_fake_provider(client)

    response = client.post("/api/v1/youtube/search", json={"query": "cats"})

    assert response.status_code == 200
    body = response.json()
    assert body["query"] == "cats"
    assert body["results"][0]["video_id"] == "abc123"
    assert body["results"][0]["title"] == "First Video"
    assert body["results"][0]["channel_title"] == "Channel One"


def test_search_returns_empty_results_list(client: TestClient) -> None:
    _install_encryptor(client)
    _configure_api_key(client)
    _install_fake_provider(client, results=[])

    response = client.post("/api/v1/youtube/search", json={"query": "nonexistent"})

    assert response.status_code == 200
    assert response.json()["results"] == []


def test_search_returns_503_when_the_provider_fails(client: TestClient) -> None:
    _install_encryptor(client)
    _configure_api_key(client)
    _install_fake_provider(client, raises=True)

    response = client.post("/api/v1/youtube/search", json={"query": "cats"})

    assert response.status_code == 503


def test_openapi_schema_documents_the_youtube_endpoints(client: TestClient) -> None:
    response = client.get("/openapi.json")

    assert response.status_code == 200
    paths = response.json()["paths"]
    assert "get" in paths["/api/v1/youtube/status"]
    assert "post" in paths["/api/v1/youtube/search"]
    assert "put" in paths["/api/v1/youtube/api-key"]
    assert "delete" in paths["/api/v1/youtube/api-key"]
