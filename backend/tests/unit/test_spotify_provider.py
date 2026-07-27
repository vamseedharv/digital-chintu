from collections.abc import Callable

import httpx
import pytest

from app.core.spotify.spotify_provider import SpotifyApiProvider
from app.domain.spotify import (
    SpotifyAuthError,
    SpotifyNoActiveDeviceError,
    SpotifyPremiumRequiredError,
    SpotifyProviderError,
)

_TOKEN_PAYLOAD = {
    "access_token": "access-123",
    "token_type": "Bearer",
    "scope": "user-read-playback-state",
    "expires_in": 3600,
    "refresh_token": "refresh-456",
}

_PLAYBACK_PAYLOAD = {
    "device": {"name": "Kitchen speaker"},
    "progress_ms": 5000,
    "is_playing": True,
    "item": {
        "name": "Song Title",
        "artists": [{"name": "Artist One"}, {"name": "Artist Two"}],
        "album": {
            "name": "Album Title",
            "images": [{"url": "https://example.com/art.jpg", "height": 640, "width": 640}],
        },
        "duration_ms": 200000,
    },
}


def _provider(
    handler: Callable[[httpx.Request], httpx.Response], *, timeout_seconds: float = 5.0
) -> SpotifyApiProvider:
    transport = httpx.MockTransport(handler)
    return SpotifyApiProvider(timeout_seconds=timeout_seconds, transport=transport)


def test_build_authorize_url_includes_all_expected_query_params() -> None:
    provider = SpotifyApiProvider()

    url = provider.build_authorize_url(
        client_id="client-abc",
        redirect_uri="http://localhost:8000/api/v1/spotify/callback",
        state="state-xyz",
        scopes=["user-read-playback-state", "user-modify-playback-state"],
    )

    assert url.startswith("https://accounts.spotify.com/authorize?")
    assert "client_id=client-abc" in url
    assert "response_type=code" in url
    assert "state=state-xyz" in url
    assert "user-read-playback-state" in url
    assert "user-modify-playback-state" in url


def test_exchange_code_sends_basic_auth_and_form_body() -> None:
    seen: dict[str, object] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["auth_header"] = request.headers.get("Authorization")
        seen["body"] = dict(httpx.QueryParams(request.content.decode()))
        return httpx.Response(200, json=_TOKEN_PAYLOAD)

    provider = _provider(handler)

    tokens = provider.exchange_code(
        client_id="client-abc",
        client_secret="secret-xyz",
        redirect_uri="http://localhost:8000/api/v1/spotify/callback",
        code="auth-code-1",
    )

    assert tokens.access_token == "access-123"
    assert tokens.refresh_token == "refresh-456"
    assert tokens.expires_in == 3600
    assert seen["auth_header"] is not None
    assert str(seen["auth_header"]).startswith("Basic ")
    assert seen["body"] == {
        "grant_type": "authorization_code",
        "code": "auth-code-1",
        "redirect_uri": "http://localhost:8000/api/v1/spotify/callback",
    }


def test_exchange_code_raises_auth_error_on_400() -> None:
    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(400, json={"error": "invalid_grant"})

    provider = _provider(handler)

    with pytest.raises(SpotifyAuthError):
        provider.exchange_code(
            client_id="client-abc",
            client_secret="secret-xyz",
            redirect_uri="http://localhost:8000/api/v1/spotify/callback",
            code="bad-code",
        )


def test_exchange_code_raises_auth_error_on_401() -> None:
    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(401, json={"error": "invalid_client"})

    provider = _provider(handler)

    with pytest.raises(SpotifyAuthError):
        provider.exchange_code(
            client_id="bad-client",
            client_secret="bad-secret",
            redirect_uri="http://localhost:8000/api/v1/spotify/callback",
            code="code",
        )


def test_exchange_code_raises_provider_error_on_network_failure() -> None:
    def handler(_request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("boom")

    provider = _provider(handler)

    with pytest.raises(SpotifyProviderError, match="token request failed"):
        provider.exchange_code(
            client_id="client-abc",
            client_secret="secret-xyz",
            redirect_uri="http://localhost:8000/api/v1/spotify/callback",
            code="code",
        )


def test_refresh_access_token_returns_new_access_token() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        body = dict(httpx.QueryParams(request.content.decode()))
        assert body["grant_type"] == "refresh_token"
        assert body["refresh_token"] == "refresh-456"
        return httpx.Response(200, json={**_TOKEN_PAYLOAD, "refresh_token": None})

    provider = _provider(handler)

    tokens = provider.refresh_access_token(
        client_id="client-abc", client_secret="secret-xyz", refresh_token="refresh-456"
    )

    assert tokens.access_token == "access-123"
    assert tokens.refresh_token is None


def test_refresh_access_token_raises_auth_error_on_401() -> None:
    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(401, json={"error": "invalid_grant"})

    provider = _provider(handler)

    with pytest.raises(SpotifyAuthError):
        provider.refresh_access_token(
            client_id="client-abc", client_secret="secret-xyz", refresh_token="revoked"
        )


def test_get_playback_returns_none_on_204() -> None:
    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(204)

    provider = _provider(handler)

    assert provider.get_playback(access_token="token") is None


def test_get_playback_parses_full_track_payload() -> None:
    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=_PLAYBACK_PAYLOAD)

    provider = _provider(handler)

    state = provider.get_playback(access_token="token")

    assert state is not None
    assert state.is_playing is True
    assert state.track_name == "Song Title"
    assert state.artist_name == "Artist One, Artist Two"
    assert state.album_name == "Album Title"
    assert state.album_art_url == "https://example.com/art.jpg"
    assert state.progress_ms == 5000
    assert state.duration_ms == 200000
    assert state.device_name == "Kitchen speaker"


def test_get_playback_handles_active_device_with_nothing_loaded() -> None:
    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200, json={"device": {"name": "Bedroom speaker"}, "is_playing": False, "item": None}
        )

    provider = _provider(handler)

    state = provider.get_playback(access_token="token")

    assert state is not None
    assert state.is_playing is False
    assert state.track_name is None
    assert state.device_name == "Bedroom speaker"


def test_get_playback_raises_provider_error_on_malformed_json() -> None:
    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, content=b"not json")

    provider = _provider(handler)

    with pytest.raises(SpotifyProviderError, match="Malformed Spotify playback response"):
        provider.get_playback(access_token="token")


def test_get_playback_raises_auth_error_on_401() -> None:
    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(401, json={"error": {"message": "invalid token"}})

    provider = _provider(handler)

    with pytest.raises(SpotifyAuthError):
        provider.get_playback(access_token="expired-token")


@pytest.mark.parametrize("method_name", ["play", "pause", "next_track", "previous_track"])
def test_playback_commands_succeed_on_204(method_name: str) -> None:
    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(204)

    provider = _provider(handler)
    method: Callable[..., None] = getattr(provider, method_name)

    method(access_token="token")  # no exception


def test_play_raises_no_active_device_error_on_404() -> None:
    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(404, json={"error": {"reason": "NO_ACTIVE_DEVICE"}})

    provider = _provider(handler)

    with pytest.raises(SpotifyNoActiveDeviceError):
        provider.play(access_token="token")


def test_play_raises_premium_required_error_on_403() -> None:
    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(403, json={"error": {"reason": "PREMIUM_REQUIRED"}})

    provider = _provider(handler)

    with pytest.raises(SpotifyPremiumRequiredError):
        provider.play(access_token="token")


def test_pause_raises_auth_error_on_401() -> None:
    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(401, json={"error": {"message": "invalid token"}})

    provider = _provider(handler)

    with pytest.raises(SpotifyAuthError):
        provider.pause(access_token="expired")


def test_next_track_raises_provider_error_on_network_failure() -> None:
    def handler(_request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("boom")

    provider = _provider(handler)

    with pytest.raises(SpotifyProviderError, match="Spotify request failed"):
        provider.next_track(access_token="token")
