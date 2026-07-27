"""Adapts `025_Spotify`'s own `SpotifyService` to the unified
`app.domain.media.MediaSource` interface (028_Media_Controller). Not a
new integration with Spotify's API — it's a thin translation layer over
the same `SpotifyService`/`SpotifyUnavailable` contract
`app/api/v1/endpoints/spotify.py` already calls directly for its own,
Spotify-specific dashboard widget; this adapter exists purely so the
generic `MediaControllerService` can treat Spotify the same way it
would treat any other backend-authoritative source, present or future.

Constructed fresh per request with already-resolved credentials — same
reasoning `app/api/v1/endpoints/spotify.py`'s own handlers already
follow: credentials are Secrets, not something a startup singleton can
hold, so there is nothing to construct until a request actually needs
it (see `app/api/v1/endpoints/media.py`).
"""

from collections.abc import Callable

from app.domain.media import MediaSourceError, NowPlaying
from app.domain.spotify import PlaybackState
from app.services.spotify_service import SpotifyService, SpotifyUnavailable

_SOURCE_LABEL = "Spotify"


def _to_now_playing(state: PlaybackState) -> NowPlaying:
    return NowPlaying(
        source_id="spotify",
        source_label=_SOURCE_LABEL,
        title=state.track_name or "Unknown track",
        subtitle=state.artist_name,
        artwork_url=state.album_art_url,
        is_playing=state.is_playing,
        supports_play=True,
        supports_pause=True,
        supports_next=True,
        supports_previous=True,
    )


class SpotifyMediaSource:
    """Implements `app.domain.media.MediaSource`."""

    source_id = "spotify"

    def __init__(
        self,
        spotify_service: SpotifyService,
        *,
        client_id: str,
        client_secret: str,
        refresh_token: str,
    ) -> None:
        self._spotify_service = spotify_service
        self._client_id = client_id
        self._client_secret = client_secret
        self._refresh_token = refresh_token

    def get_now_playing(self) -> NowPlaying | None:
        try:
            state = self._spotify_service.get_playback(
                self._client_id, self._client_secret, self._refresh_token
            )
        except SpotifyUnavailable as exc:
            raise MediaSourceError(str(exc)) from exc
        return _to_now_playing(state) if state is not None else None

    def play(self) -> None:
        self._run(self._spotify_service.play)

    def pause(self) -> None:
        self._run(self._spotify_service.pause)

    def next_track(self) -> None:
        self._run(self._spotify_service.next_track)

    def previous_track(self) -> None:
        self._run(self._spotify_service.previous_track)

    def _run(self, command: Callable[[str, str, str], None]) -> None:
        try:
            command(self._client_id, self._client_secret, self._refresh_token)
        except SpotifyUnavailable as exc:
            raise MediaSourceError(str(exc)) from exc
