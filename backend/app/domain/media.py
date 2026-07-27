"""Domain-level concepts for the unified media controller
(028_Media_Controller) — framework-independent, no Pydantic/SQLAlchemy
coupling. See docs/features/028_Media_Controller.md.

This is the unifying now-playing/transport-controls surface across
*backend-authoritative* media sources — a source whose playback state
the backend can actually query (today: `025_Spotify`, via Spotify's own
Web API). `026_YouTube` deliberately does **not** implement
`MediaSource`: its playback happens entirely client-side (an embedded
IFrame player), so there is no backend truth to query at all — the
frontend's own `useNowPlaying` hook unifies Spotify's backend-reported
state with YouTube's client-only state directly, see
frontend-dashboard/src/api/useNowPlaying.ts. This asymmetry is a
deliberate, documented design choice (see the feature doc's own
"Architecture" section), not an oversight.
"""

from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True)
class NowPlaying:
    """A single, source-agnostic snapshot of "what's currently playing"
    — the normalized shape every `MediaSource` implementation translates
    its own provider-specific data into, so a caller (the REST endpoint,
    and ultimately the frontend's unified widget) never needs to know
    which concrete source produced it. The `supports_*` flags let a
    source that can't offer every transport control (a hypothetical
    future read-only source, for instance) say so honestly, rather than
    the caller assuming every control is always available."""

    source_id: str
    source_label: str
    title: str
    subtitle: str | None
    artwork_url: str | None
    is_playing: bool
    supports_play: bool
    supports_pause: bool
    supports_next: bool
    supports_previous: bool


class MediaSourceError(Exception):
    """Raised by a `MediaSource` implementation when a request to the
    underlying provider fails (mirrors `SpotifyUnavailable`'s own
    fail-soft shape, translated up one layer). Caught by
    `app/services/media_controller_service.py`, never expected to
    escape it — a single misbehaving source degrades that source's own
    contribution, not the whole controller."""


class MediaSource(Protocol):
    """A pluggable, backend-authoritative media source — the interface
    `app/services/media_controller_service.py` depends on, so tests can
    inject a fake instead of a real provider. The only real
    implementation today is
    `app/core/media/spotify_media_source.py`'s `SpotifyMediaSource`."""

    source_id: str

    def get_now_playing(self) -> NowPlaying | None: ...

    def play(self) -> None: ...

    def pause(self) -> None: ...

    def next_track(self) -> None: ...

    def previous_track(self) -> None: ...
