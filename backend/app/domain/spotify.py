"""Domain-level concepts for Spotify playback control (025_Spotify) —
framework-independent, no httpx/Pydantic coupling. See
docs/features/025_Spotify.md.

This is the app's first OAuth (Authorization Code flow) integration —
unlike 022_Google_Calendar's deliberately non-OAuth "secret address"
feed or 023_Weather's single static API key. Three credential shapes are
involved, all Secrets (see app/services/secrets_service.py), never
Settings: a `client_id`/`client_secret` pair (the user's own Spotify
Developer Dashboard app registration) and a `refresh_token` (obtained by
completing the OAuth authorization flow once, against the user's own
Spotify account). No access token is ever persisted — see
app/services/spotify_service.py's own docstring for why.
"""

from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True)
class SpotifyTokens:
    """The result of exchanging an authorization code, or refreshing an
    existing `refresh_token`, against Spotify's Accounts service. Spotify
    only returns a new `refresh_token` on the *initial* code exchange —
    a refresh call re-uses the existing one (Spotify's own contract), so
    `refresh_token` is `None` on a refresh response; the caller (see
    app/services/spotify_service.py) keeps whichever one it already had
    stored in that case."""

    access_token: str
    refresh_token: str | None
    expires_in: int


@dataclass(frozen=True)
class PlaybackState:
    """A snapshot of what's currently playing on the user's Spotify
    account, as returned by a single `SpotifyProvider.get_playback()`
    call. All track fields are `None` together when Spotify reports an
    active device but nothing loaded; the whole `PlaybackState` itself is
    `None` (not this dataclass) when there's no active device at all —
    see `SpotifyProvider.get_playback`'s own docstring."""

    is_playing: bool
    track_name: str | None
    artist_name: str | None
    album_name: str | None
    album_art_url: str | None
    progress_ms: int | None
    duration_ms: int | None
    device_name: str | None


class SpotifyProviderError(Exception):
    """Raised by a `SpotifyProvider` implementation when a request to
    Spotify fails for a reason that isn't one of the more specific
    errors below (network error, malformed response, an unexpected HTTP
    status). Caught by app/services/spotify_service.py, never expected
    to escape it."""


class SpotifyAuthError(SpotifyProviderError):
    """The client_id/client_secret are invalid, or the refresh_token has
    been revoked/expired (e.g. the user disconnected this app from their
    Spotify account settings — see docs/features/025_Spotify.md's
    "Revocation" section). Distinguished from a generic
    `SpotifyProviderError` so the service layer can surface a "reconnect
    your Spotify account" message instead of a generic failure."""


class SpotifyNoActiveDeviceError(SpotifyProviderError):
    """A playback command (play/pause/next/previous) was sent but no
    Spotify Connect device is currently active — Spotify's own
    `NO_ACTIVE_DEVICE` response. Distinguished so the service layer can
    surface "open Spotify on a device" instead of a generic failure."""


class SpotifyPremiumRequiredError(SpotifyProviderError):
    """A playback *control* command (play/pause/next/previous) was
    rejected because the connected Spotify account isn't Premium —
    Spotify's own `PREMIUM_REQUIRED` response (see docs/features/
    025_Spotify.md's "Provider decision" for why this is a genuine,
    verified platform constraint, not something Digital Chintu imposes).
    Read-only playback status has no such requirement."""


class SpotifyProvider(Protocol):
    """A pluggable Spotify Web API backend — the interface
    app/services/spotify_service.py depends on, so tests can inject a
    fake instead of hitting the real API. The only real implementation
    today is app/core/spotify/spotify_provider.py's `SpotifyApiProvider`.

    Every method except `build_authorize_url` makes a real HTTP call and
    can raise `SpotifyProviderError` (or one of its two subclasses
    above). `build_authorize_url` is pure string construction and never
    fails."""

    def build_authorize_url(
        self, *, client_id: str, redirect_uri: str, state: str, scopes: list[str]
    ) -> str: ...

    def exchange_code(
        self, *, client_id: str, client_secret: str, redirect_uri: str, code: str
    ) -> SpotifyTokens: ...

    def refresh_access_token(
        self, *, client_id: str, client_secret: str, refresh_token: str
    ) -> SpotifyTokens: ...

    def get_playback(self, *, access_token: str) -> PlaybackState | None: ...

    def play(self, *, access_token: str) -> None: ...

    def pause(self, *, access_token: str) -> None: ...

    def next_track(self, *, access_token: str) -> None: ...

    def previous_track(self, *, access_token: str) -> None: ...
