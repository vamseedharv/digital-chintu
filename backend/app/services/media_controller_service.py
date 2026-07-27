"""Business logic for the unified media controller (028_Media_
Controller): aggregates zero or more backend-authoritative
`MediaSource`s (today: just Spotify, when configured — see
app/api/v1/endpoints/media.py) into a single now-playing snapshot and a
single set of transport controls, and turns "nothing is playing
anywhere" or "the active source's own call failed" into one
`MediaControllerUnavailable` a caller can catch and react to however
fits its own context — mirrors app/services/weather_service.py's
`WeatherUnavailable` shape.

Deliberately has no concept of "priority" or "which source the user
started most recently" — with at most one real backend-authoritative
source today, "the first (and only) one reporting something playing"
is the entire resolution rule needed. The frontend's own
`useNowPlaying` hook is where a genuine multi-source recency rule lives,
because that is the layer that actually has two heterogeneous sources
to reconcile (this backend-side aggregation plus YouTube's client-only
state) — see docs/features/028_Media_Controller.md's own "Architecture"
section.
"""

import logging
from collections.abc import Callable

from app.domain.media import MediaSource, MediaSourceError, NowPlaying

logger = logging.getLogger(__name__)


class MediaControllerUnavailable(Exception):
    """Nothing is currently playing on any configured source, or the
    active source's own control call failed. Always fails soft — never
    raised past this module without being deliberately caught by a
    caller."""


class MediaControllerService:
    def __init__(self, sources: list[MediaSource]) -> None:
        self._sources = sources

    def get_now_playing(self) -> NowPlaying | None:
        for source in self._sources:
            now_playing = self._safe_now_playing(source)
            if now_playing is not None:
                return now_playing
        return None

    def play(self) -> None:
        self._run_on_active_source(lambda source: source.play())

    def pause(self) -> None:
        self._run_on_active_source(lambda source: source.pause())

    def next_track(self) -> None:
        self._run_on_active_source(lambda source: source.next_track())

    def previous_track(self) -> None:
        self._run_on_active_source(lambda source: source.previous_track())

    def _run_on_active_source(self, action: Callable[[MediaSource], None]) -> None:
        source = self._active_source()
        if source is None:
            raise MediaControllerUnavailable("Nothing is currently playing.")
        try:
            action(source)
        except MediaSourceError as exc:
            raise MediaControllerUnavailable(str(exc)) from exc

    def _active_source(self) -> MediaSource | None:
        for source in self._sources:
            if self._safe_now_playing(source) is not None:
                return source
        return None

    def _safe_now_playing(self, source: MediaSource) -> NowPlaying | None:
        try:
            return source.get_now_playing()
        except MediaSourceError:
            logger.exception("Media source '%s' failed", source.source_id)
            return None
