import pytest

from app.domain.media import MediaSourceError, NowPlaying
from app.services.media_controller_service import MediaControllerService, MediaControllerUnavailable

_SPOTIFY_NOW_PLAYING = NowPlaying(
    source_id="spotify",
    source_label="Spotify",
    title="Song",
    subtitle="Artist",
    artwork_url="https://example.com/art.jpg",
    is_playing=True,
    supports_play=True,
    supports_pause=True,
    supports_next=True,
    supports_previous=True,
)


class _FakeSource:
    def __init__(
        self,
        source_id: str,
        *,
        now_playing: NowPlaying | None = None,
        raises_now_playing: bool = False,
        raises_commands: bool = False,
    ) -> None:
        self.source_id = source_id
        self._now_playing = now_playing
        self._raises_now_playing = raises_now_playing
        self._raises_commands = raises_commands
        self.commands: list[str] = []

    def get_now_playing(self) -> NowPlaying | None:
        if self._raises_now_playing:
            raise MediaSourceError("boom")
        return self._now_playing

    def play(self) -> None:
        self._record("play")

    def pause(self) -> None:
        self._record("pause")

    def next_track(self) -> None:
        self._record("next")

    def previous_track(self) -> None:
        self._record("previous")

    def _record(self, name: str) -> None:
        if self._raises_commands:
            raise MediaSourceError("boom")
        self.commands.append(name)


def test_get_now_playing_returns_none_when_no_sources_are_configured() -> None:
    service = MediaControllerService([])

    assert service.get_now_playing() is None


def test_get_now_playing_returns_the_only_sources_now_playing() -> None:
    source = _FakeSource("spotify", now_playing=_SPOTIFY_NOW_PLAYING)
    service = MediaControllerService([source])

    assert service.get_now_playing() == _SPOTIFY_NOW_PLAYING


def test_get_now_playing_returns_none_when_the_source_has_nothing_playing() -> None:
    source = _FakeSource("spotify", now_playing=None)
    service = MediaControllerService([source])

    assert service.get_now_playing() is None


def test_get_now_playing_skips_a_failing_source_and_tries_the_next() -> None:
    failing = _FakeSource("broken", raises_now_playing=True)
    working = _FakeSource("spotify", now_playing=_SPOTIFY_NOW_PLAYING)
    service = MediaControllerService([failing, working])

    assert service.get_now_playing() == _SPOTIFY_NOW_PLAYING


def test_get_now_playing_returns_the_first_source_with_something_playing() -> None:
    first = _FakeSource("first", now_playing=None)
    second_playing = NowPlaying(
        source_id="second",
        source_label="Second",
        title="Other song",
        subtitle=None,
        artwork_url=None,
        is_playing=True,
        supports_play=True,
        supports_pause=True,
        supports_next=True,
        supports_previous=True,
    )
    second = _FakeSource("second", now_playing=second_playing)
    service = MediaControllerService([first, second])

    assert service.get_now_playing() == second_playing


@pytest.mark.parametrize(
    ("method_name", "expected_command"),
    [("play", "play"), ("pause", "pause"), ("next_track", "next"), ("previous_track", "previous")],
)
def test_control_methods_delegate_to_the_active_source(
    method_name: str, expected_command: str
) -> None:
    source = _FakeSource("spotify", now_playing=_SPOTIFY_NOW_PLAYING)
    service = MediaControllerService([source])

    getattr(service, method_name)()

    assert source.commands == [expected_command]


@pytest.mark.parametrize("method_name", ["play", "pause", "next_track", "previous_track"])
def test_control_methods_raise_when_nothing_is_playing(method_name: str) -> None:
    source = _FakeSource("spotify", now_playing=None)
    service = MediaControllerService([source])

    with pytest.raises(MediaControllerUnavailable, match="Nothing is currently playing"):
        getattr(service, method_name)()


def test_control_methods_raise_when_no_sources_are_configured() -> None:
    service = MediaControllerService([])

    with pytest.raises(MediaControllerUnavailable):
        service.play()


def test_control_methods_raise_media_controller_unavailable_when_the_source_command_fails() -> (
    None
):
    source = _FakeSource("spotify", now_playing=_SPOTIFY_NOW_PLAYING, raises_commands=True)
    service = MediaControllerService([source])

    with pytest.raises(MediaControllerUnavailable):
        service.play()
