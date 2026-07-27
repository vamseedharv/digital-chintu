"""Unit tests for `SpotifyMediaSource` (028_Media_Controller). Wires a
real `SpotifyService` to a fake `SpotifyProvider` — the same
`_FakeProvider` shape `tests/unit/test_spotify_service.py` already
established for itself — rather than faking `SpotifyService` directly,
so this test exercises the real translation boundary between
`SpotifyService`'s own contract and `MediaSource`'s normalized one.
"""

import pytest

from app.core.media.spotify_media_source import SpotifyMediaSource
from app.domain.media import MediaSourceError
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
    def __init__(self, *, playback: PlaybackState | None = _STATE, raises: bool = False) -> None:
        self.playback = playback
        self.raises = raises
        self.last_command: str | None = None

    def build_authorize_url(self, **_kwargs: object) -> str:
        raise NotImplementedError

    def exchange_code(self, **_kwargs: object) -> SpotifyTokens:
        raise NotImplementedError

    def refresh_access_token(self, **_kwargs: object) -> SpotifyTokens:
        return SpotifyTokens(access_token="access-1", refresh_token=None, expires_in=3600)

    def get_playback(self, *, access_token: str) -> PlaybackState | None:
        if self.raises:
            raise SpotifyProviderError("boom")
        return self.playback

    def play(self, *, access_token: str) -> None:
        self.last_command = "play"
        if self.raises:
            raise SpotifyProviderError("boom")

    def pause(self, *, access_token: str) -> None:
        self.last_command = "pause"
        if self.raises:
            raise SpotifyProviderError("boom")

    def next_track(self, *, access_token: str) -> None:
        self.last_command = "next"
        if self.raises:
            raise SpotifyProviderError("boom")

    def previous_track(self, *, access_token: str) -> None:
        self.last_command = "previous"
        if self.raises:
            raise SpotifyProviderError("boom")


def _source(provider: _FakeProvider) -> SpotifyMediaSource:
    spotify_service = SpotifyService(provider, redirect_uri="http://cb")
    return SpotifyMediaSource(
        spotify_service,
        client_id="client-abc",
        client_secret="secret-xyz",
        refresh_token="refresh-1",
    )


def test_get_now_playing_normalizes_the_playback_state() -> None:
    source = _source(_FakeProvider(playback=_STATE))

    now_playing = source.get_now_playing()

    assert now_playing is not None
    assert now_playing.source_id == "spotify"
    assert now_playing.source_label == "Spotify"
    assert now_playing.title == "Song"
    assert now_playing.subtitle == "Artist"
    assert now_playing.artwork_url == "https://example.com/art.jpg"
    assert now_playing.is_playing is True
    assert now_playing.supports_play is True
    assert now_playing.supports_pause is True
    assert now_playing.supports_next is True
    assert now_playing.supports_previous is True


def test_get_now_playing_falls_back_to_unknown_track_for_a_missing_title() -> None:
    state = PlaybackState(
        is_playing=False,
        track_name=None,
        artist_name=None,
        album_name=None,
        album_art_url=None,
        progress_ms=None,
        duration_ms=None,
        device_name=None,
    )
    source = _source(_FakeProvider(playback=state))

    now_playing = source.get_now_playing()

    assert now_playing is not None
    assert now_playing.title == "Unknown track"
    assert now_playing.subtitle is None


def test_get_now_playing_returns_none_when_nothing_is_playing() -> None:
    source = _source(_FakeProvider(playback=None))

    assert source.get_now_playing() is None


def test_get_now_playing_raises_media_source_error_when_the_provider_fails() -> None:
    source = _source(_FakeProvider(raises=True))

    with pytest.raises(MediaSourceError):
        source.get_now_playing()


@pytest.mark.parametrize(
    ("method_name", "expected_command"),
    [("play", "play"), ("pause", "pause"), ("next_track", "next"), ("previous_track", "previous")],
)
def test_control_methods_delegate_to_the_provider(method_name: str, expected_command: str) -> None:
    provider = _FakeProvider()
    source = _source(provider)

    getattr(source, method_name)()

    assert provider.last_command == expected_command


@pytest.mark.parametrize("method_name", ["play", "pause", "next_track", "previous_track"])
def test_control_methods_raise_media_source_error_when_the_provider_fails(
    method_name: str,
) -> None:
    provider = _FakeProvider(raises=True)
    source = _source(provider)

    with pytest.raises(MediaSourceError):
        getattr(source, method_name)()


def test_get_now_playing_raises_media_source_error_on_no_active_device() -> None:
    class _NoDeviceProvider(_FakeProvider):
        def get_playback(self, *, access_token: str) -> PlaybackState | None:
            raise SpotifyNoActiveDeviceError("open Spotify on a device first")

    source = _source(_NoDeviceProvider())

    with pytest.raises(MediaSourceError):
        source.get_now_playing()
