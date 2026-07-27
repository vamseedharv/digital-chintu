"""Integration tests for Spotify playback control (025_Spotify). See
docs/features/025_Spotify.md. `client` (tests/conftest.py) constructs the
app with no `SECRET_ENCRYPTION_KEY`/`SPOTIFY_REDIRECT_URI` configured, so
every endpoint here starts out unavailable. Tests that need a working
handshake/playback install a real `FernetEncryptor` (mirroring
test_secrets_api.py's own `_install_encryptor`) and swap
`app.state.spotify_service` for one backed by `_FakeProvider` with a
configured `redirect_uri` — mirroring test_calendar_api.py's/
test_weather_api.py's exact pattern for their own `app.state.*_service`.
"""

from cryptography.fernet import Fernet
from fastapi.testclient import TestClient

from app.core.secrets.fernet_encryptor import FernetEncryptor
from app.domain.spotify import (
    PlaybackState,
    SpotifyNoActiveDeviceError,
    SpotifyProviderError,
    SpotifyTokens,
)
from app.services.spotify_service import SpotifyService

_STATE = PlaybackState(
    is_playing=True,
    track_name="Song",
    artist_name="Artist",
    album_name="Album",
    album_art_url="https://example.com/art.jpg",
    progress_ms=1000,
    duration_ms=200000,
    device_name="Kitchen speaker",
)


class _FakeProvider:
    def __init__(
        self,
        *,
        command_raises: SpotifyProviderError | None = None,
        playback_result: PlaybackState | None = _STATE,
    ) -> None:
        self.command_raises = command_raises
        self.playback_result = playback_result

    def build_authorize_url(
        self, *, client_id: str, redirect_uri: str, state: str, scopes: list[str]
    ) -> str:
        return f"https://accounts.spotify.com/authorize?client_id={client_id}&state={state}"

    def exchange_code(
        self, *, client_id: str, client_secret: str, redirect_uri: str, code: str
    ) -> SpotifyTokens:
        return SpotifyTokens(access_token="access-1", refresh_token="refresh-1", expires_in=3600)

    def refresh_access_token(
        self, *, client_id: str, client_secret: str, refresh_token: str
    ) -> SpotifyTokens:
        return SpotifyTokens(access_token="access-2", refresh_token=None, expires_in=3600)

    def get_playback(self, *, access_token: str) -> PlaybackState | None:
        if self.command_raises:
            raise self.command_raises
        return self.playback_result

    def play(self, *, access_token: str) -> None:
        if self.command_raises:
            raise self.command_raises

    def pause(self, *, access_token: str) -> None:
        if self.command_raises:
            raise self.command_raises

    def next_track(self, *, access_token: str) -> None:
        if self.command_raises:
            raise self.command_raises

    def previous_track(self, *, access_token: str) -> None:
        if self.command_raises:
            raise self.command_raises


def _install_encryptor(client: TestClient) -> None:
    client.app.state.secret_encryptor = FernetEncryptor(  # type: ignore[attr-defined]
        Fernet.generate_key().decode("utf-8")
    )


def _install_fake_service(
    client: TestClient,
    *,
    redirect_uri: str | None = "http://localhost:8000/api/v1/spotify/callback",
    command_raises: SpotifyProviderError | None = None,
    playback_result: PlaybackState | None = _STATE,
) -> None:
    client.app.state.spotify_service = SpotifyService(  # type: ignore[attr-defined]
        _FakeProvider(command_raises=command_raises, playback_result=playback_result),
        redirect_uri=redirect_uri,
    )


def _configure_credentials(client: TestClient) -> None:
    response = client.put(
        "/api/v1/spotify/credentials",
        json={"client_id": "client-abc", "client_secret": "secret-xyz"},
    )
    assert response.status_code == 200


def _connect(client: TestClient) -> None:
    """Completes a full authorize -> callback handshake against the
    already-installed fake service, leaving a refresh_token stored."""
    authorize_response = client.get("/api/v1/spotify/authorize")
    assert authorize_response.status_code == 200
    authorize_url = authorize_response.json()["authorize_url"]
    state = authorize_url.split("state=")[1]

    callback_response = client.get(
        "/api/v1/spotify/callback",
        params={"code": "auth-code", "state": state},
        follow_redirects=False,
    )
    assert callback_response.status_code in (302, 307)
    assert "spotify=connected" in callback_response.headers["location"]


def test_status_reports_unconfigured_and_disconnected_by_default(client: TestClient) -> None:
    response = client.get("/api/v1/spotify/status")

    assert response.status_code == 200
    assert response.json() == {"configured": False, "connected": False}


def test_set_credentials_requires_an_encryption_key(client: TestClient) -> None:
    response = client.put(
        "/api/v1/spotify/credentials",
        json={"client_id": "client-abc", "client_secret": "secret-xyz"},
    )

    assert response.status_code == 503


def test_set_credentials_rejects_blank_client_id(client: TestClient) -> None:
    _install_encryptor(client)

    response = client.put(
        "/api/v1/spotify/credentials", json={"client_id": "  ", "client_secret": "secret-xyz"}
    )

    assert response.status_code == 422


def test_set_credentials_marks_status_configured(client: TestClient) -> None:
    _install_encryptor(client)

    _configure_credentials(client)

    assert client.get("/api/v1/spotify/status").json() == {
        "configured": True,
        "connected": False,
    }


def test_delete_credentials_clears_configured_status(client: TestClient) -> None:
    _install_encryptor(client)
    _configure_credentials(client)

    response = client.delete("/api/v1/spotify/credentials")

    assert response.status_code == 204
    assert client.get("/api/v1/spotify/status").json() == {
        "configured": False,
        "connected": False,
    }


def test_delete_credentials_is_idempotent(client: TestClient) -> None:
    response = client.delete("/api/v1/spotify/credentials")

    assert response.status_code == 204


def test_authorize_returns_503_when_credentials_not_configured(client: TestClient) -> None:
    response = client.get("/api/v1/spotify/authorize")

    assert response.status_code == 503


def test_authorize_returns_503_when_redirect_uri_not_configured(client: TestClient) -> None:
    _install_encryptor(client)
    _configure_credentials(client)
    _install_fake_service(client, redirect_uri=None)

    response = client.get("/api/v1/spotify/authorize")

    assert response.status_code == 503


def test_authorize_returns_a_spotify_url_once_configured(client: TestClient) -> None:
    _install_encryptor(client)
    _configure_credentials(client)
    _install_fake_service(client)

    response = client.get("/api/v1/spotify/authorize")

    assert response.status_code == 200
    assert response.json()["authorize_url"].startswith("https://accounts.spotify.com/authorize")


def test_callback_redirects_with_error_flag_when_spotify_reports_an_error(
    client: TestClient,
) -> None:
    response = client.get(
        "/api/v1/spotify/callback", params={"error": "access_denied"}, follow_redirects=False
    )

    assert response.status_code in (302, 307)
    assert "spotify=error" in response.headers["location"]


def test_callback_redirects_with_error_flag_when_state_is_missing(client: TestClient) -> None:
    response = client.get(
        "/api/v1/spotify/callback", params={"code": "auth-code"}, follow_redirects=False
    )

    assert "spotify=error" in response.headers["location"]


def test_callback_redirects_with_error_flag_when_state_does_not_match(
    client: TestClient,
) -> None:
    _install_encryptor(client)
    _configure_credentials(client)
    _install_fake_service(client)
    client.get("/api/v1/spotify/authorize")

    response = client.get(
        "/api/v1/spotify/callback",
        params={"code": "auth-code", "state": "wrong-state"},
        follow_redirects=False,
    )

    assert "spotify=error" in response.headers["location"]


def test_callback_stores_refresh_token_and_redirects_connected(client: TestClient) -> None:
    _install_encryptor(client)
    _configure_credentials(client)
    _install_fake_service(client)

    _connect(client)

    assert client.get("/api/v1/spotify/status").json() == {
        "configured": True,
        "connected": True,
    }


def test_disconnect_clears_connected_but_keeps_credentials(client: TestClient) -> None:
    _install_encryptor(client)
    _configure_credentials(client)
    _install_fake_service(client)
    _connect(client)

    response = client.delete("/api/v1/spotify/disconnect")

    assert response.status_code == 204
    assert client.get("/api/v1/spotify/status").json() == {
        "configured": True,
        "connected": False,
    }


def test_get_playback_returns_503_when_not_connected(client: TestClient) -> None:
    response = client.get("/api/v1/spotify/playback")

    assert response.status_code == 503


def test_get_playback_returns_the_current_track(client: TestClient) -> None:
    _install_encryptor(client)
    _configure_credentials(client)
    _install_fake_service(client)
    _connect(client)

    response = client.get("/api/v1/spotify/playback")

    assert response.status_code == 200
    body = response.json()
    assert body["track_name"] == "Song"
    assert body["artist_name"] == "Artist"
    assert body["is_playing"] is True


def test_get_playback_returns_null_when_nothing_is_active(client: TestClient) -> None:
    _install_encryptor(client)
    _configure_credentials(client)
    _install_fake_service(client)
    _connect(client)
    _install_fake_service(client, playback_result=None)

    response = client.get("/api/v1/spotify/playback")

    assert response.status_code == 200
    assert response.json() is None


def test_play_returns_204_on_success(client: TestClient) -> None:
    _install_encryptor(client)
    _configure_credentials(client)
    _install_fake_service(client)
    _connect(client)

    response = client.post("/api/v1/spotify/playback/play")

    assert response.status_code == 204


def test_play_returns_503_when_not_connected(client: TestClient) -> None:
    _install_encryptor(client)
    _configure_credentials(client)
    _install_fake_service(client)

    response = client.post("/api/v1/spotify/playback/play")

    assert response.status_code == 503


def test_play_returns_503_with_friendly_message_when_no_active_device(
    client: TestClient,
) -> None:
    _install_encryptor(client)
    _configure_credentials(client)
    _install_fake_service(
        client, command_raises=SpotifyNoActiveDeviceError("open Spotify on a device first")
    )
    _connect(client)

    response = client.post("/api/v1/spotify/playback/play")

    assert response.status_code == 503
    assert "device" in response.json()["detail"]


def test_pause_returns_204_on_success(client: TestClient) -> None:
    _install_encryptor(client)
    _configure_credentials(client)
    _install_fake_service(client)
    _connect(client)

    response = client.post("/api/v1/spotify/playback/pause")

    assert response.status_code == 204


def test_next_returns_204_on_success(client: TestClient) -> None:
    _install_encryptor(client)
    _configure_credentials(client)
    _install_fake_service(client)
    _connect(client)

    response = client.post("/api/v1/spotify/playback/next")

    assert response.status_code == 204


def test_previous_returns_204_on_success(client: TestClient) -> None:
    _install_encryptor(client)
    _configure_credentials(client)
    _install_fake_service(client)
    _connect(client)

    response = client.post("/api/v1/spotify/playback/previous")

    assert response.status_code == 204


def test_openapi_schema_documents_the_spotify_endpoints(client: TestClient) -> None:
    response = client.get("/openapi.json")

    assert response.status_code == 200
    paths = response.json()["paths"]
    assert "get" in paths["/api/v1/spotify/status"]
    assert "put" in paths["/api/v1/spotify/credentials"]
    assert "get" in paths["/api/v1/spotify/authorize"]
    assert "get" in paths["/api/v1/spotify/callback"]
    assert "get" in paths["/api/v1/spotify/playback"]
    assert "post" in paths["/api/v1/spotify/playback/play"]
