from datetime import UTC, datetime, timedelta

import pytest

from app.domain.spotify import (
    PlaybackState,
    SpotifyAuthError,
    SpotifyNoActiveDeviceError,
    SpotifyPremiumRequiredError,
    SpotifyProviderError,
    SpotifyTokens,
)
from app.services.spotify_service import SpotifyService, SpotifyUnavailable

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
    """`exchange_raises` only affects `exchange_code`; `refresh_raises`
    only affects `refresh_access_token`; `command_raises` only affects
    get_playback/play/pause/next_track/previous_track — kept independent
    so a test can simulate "refreshing the access token succeeds, but
    the actual playback command fails" without the refresh step itself
    also failing for the same reason."""

    def __init__(
        self,
        *,
        refresh_raises: SpotifyProviderError | None = None,
        command_raises: SpotifyProviderError | None = None,
    ) -> None:
        self.exchange_raises: SpotifyProviderError | None = None
        self.refresh_raises = refresh_raises
        self.command_raises = command_raises
        self.last_authorize_call: dict[str, object] | None = None
        self.last_exchange_call: dict[str, object] | None = None
        self.last_refresh_call: dict[str, object] | None = None
        self.last_command: str | None = None
        self.exchange_tokens = SpotifyTokens(
            access_token="access-1", refresh_token="refresh-1", expires_in=3600
        )
        self.refresh_tokens = SpotifyTokens(
            access_token="access-2", refresh_token=None, expires_in=3600
        )
        self.playback_result: PlaybackState | None = _STATE

    def build_authorize_url(
        self, *, client_id: str, redirect_uri: str, state: str, scopes: list[str]
    ) -> str:
        self.last_authorize_call = {
            "client_id": client_id,
            "redirect_uri": redirect_uri,
            "state": state,
            "scopes": scopes,
        }
        return f"https://accounts.spotify.com/authorize?state={state}"

    def exchange_code(
        self, *, client_id: str, client_secret: str, redirect_uri: str, code: str
    ) -> SpotifyTokens:
        self.last_exchange_call = {
            "client_id": client_id,
            "client_secret": client_secret,
            "redirect_uri": redirect_uri,
            "code": code,
        }
        if self.exchange_raises:
            raise self.exchange_raises
        return self.exchange_tokens

    def refresh_access_token(
        self, *, client_id: str, client_secret: str, refresh_token: str
    ) -> SpotifyTokens:
        self.last_refresh_call = {
            "client_id": client_id,
            "client_secret": client_secret,
            "refresh_token": refresh_token,
        }
        if self.refresh_raises:
            raise self.refresh_raises
        return self.refresh_tokens

    def get_playback(self, *, access_token: str) -> PlaybackState | None:
        if self.command_raises:
            raise self.command_raises
        return self.playback_result

    def play(self, *, access_token: str) -> None:
        self.last_command = "play"
        if self.command_raises:
            raise self.command_raises

    def pause(self, *, access_token: str) -> None:
        self.last_command = "pause"
        if self.command_raises:
            raise self.command_raises

    def next_track(self, *, access_token: str) -> None:
        self.last_command = "next"
        if self.command_raises:
            raise self.command_raises

    def previous_track(self, *, access_token: str) -> None:
        self.last_command = "previous"
        if self.command_raises:
            raise self.command_raises


def _service(
    provider: _FakeProvider | None = None, *, redirect_uri: str | None = "http://cb"
) -> tuple[SpotifyService, _FakeProvider]:
    fake = provider or _FakeProvider()
    return SpotifyService(fake, redirect_uri=redirect_uri), fake


def test_get_authorize_url_raises_when_client_id_missing() -> None:
    service, _ = _service()

    with pytest.raises(SpotifyUnavailable, match="isn't configured"):
        service.get_authorize_url(None)


def test_get_authorize_url_raises_when_redirect_uri_not_configured() -> None:
    service, _ = _service(redirect_uri=None)

    with pytest.raises(SpotifyUnavailable, match="SPOTIFY_REDIRECT_URI"):
        service.get_authorize_url("client-abc")


def test_get_authorize_url_returns_providers_url_and_passes_scopes() -> None:
    service, fake = _service()

    url = service.get_authorize_url("client-abc")

    assert url.startswith("https://accounts.spotify.com/authorize?state=")
    assert fake.last_authorize_call is not None
    assert fake.last_authorize_call["client_id"] == "client-abc"
    assert fake.last_authorize_call["redirect_uri"] == "http://cb"
    assert "user-read-playback-state" in fake.last_authorize_call["scopes"]  # type: ignore[operator]


def test_exchange_code_raises_when_credentials_missing() -> None:
    service, _ = _service()

    with pytest.raises(SpotifyUnavailable, match="isn't configured"):
        service.exchange_code(None, "secret", code="code", state="state")


def test_exchange_code_raises_when_no_authorize_call_happened() -> None:
    service, _ = _service()

    with pytest.raises(SpotifyUnavailable, match="expired or was tampered"):
        service.exchange_code("client-abc", "secret-xyz", code="code", state="never-issued")


def test_exchange_code_raises_when_state_does_not_match() -> None:
    service, _ = _service()
    service.get_authorize_url("client-abc")

    with pytest.raises(SpotifyUnavailable, match="expired or was tampered"):
        service.exchange_code("client-abc", "secret-xyz", code="code", state="wrong-state")


def test_exchange_code_succeeds_with_matching_state() -> None:
    service, fake = _service()
    url = service.get_authorize_url("client-abc")
    state = url.split("state=")[1]

    refresh_token = service.exchange_code("client-abc", "secret-xyz", code="auth-code", state=state)

    assert refresh_token == "refresh-1"
    assert fake.last_exchange_call is not None
    assert fake.last_exchange_call["code"] == "auth-code"
    assert fake.last_exchange_call["redirect_uri"] == "http://cb"


def test_exchange_code_state_is_single_use() -> None:
    service, _ = _service()
    url = service.get_authorize_url("client-abc")
    state = url.split("state=")[1]

    service.exchange_code("client-abc", "secret-xyz", code="auth-code", state=state)

    with pytest.raises(SpotifyUnavailable, match="expired or was tampered"):
        service.exchange_code("client-abc", "secret-xyz", code="another-code", state=state)


def test_exchange_code_raises_when_state_has_expired() -> None:
    service, _ = _service()
    url = service.get_authorize_url("client-abc")
    state = url.split("state=")[1]
    # Force the pending state's expiry into the past, same string state.
    service._pending_state = (state, datetime.now(UTC) - timedelta(seconds=1))  # noqa: SLF001

    with pytest.raises(SpotifyUnavailable, match="expired or was tampered"):
        service.exchange_code("client-abc", "secret-xyz", code="auth-code", state=state)


def test_exchange_code_raises_when_provider_fails() -> None:
    fake = _FakeProvider()
    fake.exchange_raises = SpotifyProviderError("boom")
    service, _ = _service(fake)
    url = service.get_authorize_url("client-abc")
    state = url.split("state=")[1]

    with pytest.raises(SpotifyUnavailable, match="authorization failed"):
        service.exchange_code("client-abc", "secret-xyz", code="code", state=state)


def test_exchange_code_raises_when_no_refresh_token_returned() -> None:
    fake = _FakeProvider()
    fake.exchange_tokens = SpotifyTokens(
        access_token="access-1", refresh_token=None, expires_in=3600
    )
    service, _ = _service(fake)
    url = service.get_authorize_url("client-abc")
    state = url.split("state=")[1]

    with pytest.raises(SpotifyUnavailable, match="didn't return a refresh token"):
        service.exchange_code("client-abc", "secret-xyz", code="code", state=state)


def test_get_playback_raises_when_credentials_missing() -> None:
    service, _ = _service()

    with pytest.raises(SpotifyUnavailable, match="isn't configured"):
        service.get_playback(None, None, "refresh-1")


def test_get_playback_raises_when_not_connected() -> None:
    service, _ = _service()

    with pytest.raises(SpotifyUnavailable, match="isn't connected"):
        service.get_playback("client-abc", "secret-xyz", None)


def test_get_playback_returns_the_providers_state() -> None:
    service, _ = _service()

    state = service.get_playback("client-abc", "secret-xyz", "refresh-1")

    assert state == _STATE


def test_get_playback_raises_unavailable_on_generic_provider_error() -> None:
    fake = _FakeProvider(command_raises=SpotifyProviderError("boom"))
    service, _ = _service(fake)

    with pytest.raises(SpotifyUnavailable, match="Spotify request failed"):
        service.get_playback("client-abc", "secret-xyz", "refresh-1")


def test_play_raises_unavailable_with_no_active_device_message() -> None:
    fake = _FakeProvider(
        command_raises=SpotifyNoActiveDeviceError("open Spotify on a device first")
    )
    service, _ = _service(fake)

    with pytest.raises(SpotifyUnavailable, match="open Spotify on a device"):
        service.play("client-abc", "secret-xyz", "refresh-1")


def test_pause_raises_unavailable_with_premium_required_message() -> None:
    fake = _FakeProvider(command_raises=SpotifyPremiumRequiredError("requires Premium"))
    service, _ = _service(fake)

    with pytest.raises(SpotifyUnavailable, match="requires Premium"):
        service.pause("client-abc", "secret-xyz", "refresh-1")


def test_next_track_raises_unavailable_on_auth_error() -> None:
    fake = _FakeProvider(command_raises=SpotifyAuthError("reconnect your account"))
    service, _ = _service(fake)

    with pytest.raises(SpotifyUnavailable, match="reconnect your account"):
        service.next_track("client-abc", "secret-xyz", "refresh-1")


def test_previous_track_succeeds() -> None:
    fake = _FakeProvider()
    service, _ = _service(fake)

    service.previous_track("client-abc", "secret-xyz", "refresh-1")

    assert fake.last_command == "previous"
