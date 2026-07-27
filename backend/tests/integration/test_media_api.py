"""Integration tests for the unified media controller (028_Media_
Controller). See docs/features/028_Media_Controller.md. Reuses
test_spotify_api.py's own `_FakeProvider`/credential-configuration
pattern locally (each integration test file keeps its own copy, same
precedent test_weather_api.py/test_calendar_api.py already set) since
`app/api/v1/endpoints/media.py` builds its `SpotifyMediaSource` from the
same three Secrets `025_Spotify`'s own endpoints already use.
"""

from cryptography.fernet import Fernet
from fastapi.testclient import TestClient

from app.core.secrets.fernet_encryptor import FernetEncryptor
from app.domain.spotify import PlaybackState, SpotifyProviderError, SpotifyTokens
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
    command_raises: SpotifyProviderError | None = None,
    playback_result: PlaybackState | None = _STATE,
) -> None:
    client.app.state.spotify_service = SpotifyService(  # type: ignore[attr-defined]
        _FakeProvider(command_raises=command_raises, playback_result=playback_result),
        redirect_uri="http://localhost:8000/api/v1/spotify/callback",
    )


def _configure_credentials(client: TestClient) -> None:
    response = client.put(
        "/api/v1/spotify/credentials",
        json={"client_id": "client-abc", "client_secret": "secret-xyz"},
    )
    assert response.status_code == 200


def _connect(client: TestClient) -> None:
    authorize_response = client.get("/api/v1/spotify/authorize")
    assert authorize_response.status_code == 200
    state = authorize_response.json()["authorize_url"].split("state=")[1]

    callback_response = client.get(
        "/api/v1/spotify/callback",
        params={"code": "auth-code", "state": state},
        follow_redirects=False,
    )
    assert callback_response.status_code in (302, 307)
    assert "spotify=connected" in callback_response.headers["location"]


def _fully_connect(
    client: TestClient,
    *,
    command_raises: SpotifyProviderError | None = None,
    playback_result: PlaybackState | None = _STATE,
) -> None:
    _install_encryptor(client)
    _install_fake_service(client, command_raises=command_raises, playback_result=playback_result)
    _configure_credentials(client)
    _connect(client)


def test_now_playing_returns_null_when_nothing_is_configured(client: TestClient) -> None:
    response = client.get("/api/v1/media/now-playing")

    assert response.status_code == 200
    assert response.json() is None


def test_now_playing_returns_null_when_spotify_is_configured_but_not_connected(
    client: TestClient,
) -> None:
    _install_encryptor(client)
    _configure_credentials(client)

    response = client.get("/api/v1/media/now-playing")

    assert response.status_code == 200
    assert response.json() is None


def test_now_playing_returns_normalized_spotify_state_once_connected(
    client: TestClient,
) -> None:
    _fully_connect(client)

    response = client.get("/api/v1/media/now-playing")

    assert response.status_code == 200
    body = response.json()
    assert body["source_id"] == "spotify"
    assert body["source_label"] == "Spotify"
    assert body["title"] == "Song"
    assert body["subtitle"] == "Artist"
    assert body["artwork_url"] == "https://example.com/art.jpg"
    assert body["is_playing"] is True
    assert body["supports_play"] is True
    assert body["supports_pause"] is True
    assert body["supports_next"] is True
    assert body["supports_previous"] is True


def test_now_playing_returns_null_when_spotify_reports_nothing_playing(
    client: TestClient,
) -> None:
    _fully_connect(client, playback_result=None)

    response = client.get("/api/v1/media/now-playing")

    assert response.status_code == 200
    assert response.json() is None


def test_play_returns_503_when_nothing_is_configured(client: TestClient) -> None:
    response = client.post("/api/v1/media/play")

    assert response.status_code == 503


def test_play_returns_503_when_nothing_is_playing(client: TestClient) -> None:
    _fully_connect(client, playback_result=None)

    response = client.post("/api/v1/media/play")

    assert response.status_code == 503


def test_play_returns_204_when_active(client: TestClient) -> None:
    _fully_connect(client)

    response = client.post("/api/v1/media/play")

    assert response.status_code == 204


def test_pause_returns_204_when_active(client: TestClient) -> None:
    _fully_connect(client)

    response = client.post("/api/v1/media/pause")

    assert response.status_code == 204


def test_next_returns_204_when_active(client: TestClient) -> None:
    _fully_connect(client)

    response = client.post("/api/v1/media/next")

    assert response.status_code == 204


def test_previous_returns_204_when_active(client: TestClient) -> None:
    _fully_connect(client)

    response = client.post("/api/v1/media/previous")

    assert response.status_code == 204


def test_play_returns_503_when_the_provider_command_fails(client: TestClient) -> None:
    _fully_connect(client, command_raises=SpotifyProviderError("boom"))

    response = client.post("/api/v1/media/play")

    assert response.status_code == 503


def test_openapi_schema_documents_the_media_endpoints(client: TestClient) -> None:
    response = client.get("/openapi.json")

    assert response.status_code == 200
    paths = response.json()["paths"]
    assert "get" in paths["/api/v1/media/now-playing"]
    assert "post" in paths["/api/v1/media/play"]
    assert "post" in paths["/api/v1/media/pause"]
    assert "post" in paths["/api/v1/media/next"]
    assert "post" in paths["/api/v1/media/previous"]
