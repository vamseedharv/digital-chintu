"""Business logic for Spotify playback control (025_Spotify): the OAuth
handshake (authorize URL -> code exchange) and playback status/control,
both delegated to a pluggable `SpotifyProvider`. Turns "not configured"
(no client credentials, no connected account, or no redirect URI) or
"the provider failed" into a single `SpotifyUnavailable` a caller (the
REST endpoint) can catch and react to however fits its own context —
mirrors app/services/weather_service.py's `WeatherUnavailable` shape.

Unlike WeatherService/NewsService, this is a **stateful singleton**
(constructed once in app.state, like app/core/voice's runtimes) rather
than a stateless collaborator: it holds a short-lived, in-memory OAuth
`state` nonce between the `/spotify/authorize` call that creates it and
the `/spotify/callback` call that must present it back, mirroring
app/services/session_memory_service.py's own "in-memory, per-process,
single default session" precedent — there's only ever one in-flight
connection attempt for a single-household deployment, so this needs no
more than one pending nonce at a time.

No access token is ever persisted (by this service or anywhere else) —
only the durable `refresh_token` (a Secret, see
app/api/v1/endpoints/spotify.py) is. Every playback call re-derives a
fresh access token via `refresh_access_token()` first — the same
"no caching, refetch fresh every time" simplicity
app/services/weather_service.py/news_service.py already established for
themselves, extended here to cover token refresh too rather than adding
an in-memory access-token cache with its own expiry-tracking bugs to get
right. Spotify's docs note a refresh call doesn't always return a new
`refresh_token`; when it doesn't, this service keeps using the existing
one (Spotify's own guidance) rather than treating that as rotation this
service must track and persist — an accepted simplification for a first
version, revisit only if real-world token revocation makes it necessary.
"""

import logging
import secrets
from collections.abc import Callable
from datetime import UTC, datetime, timedelta

from app.core.validation import validate_short_text
from app.domain.spotify import (
    PlaybackState,
    SpotifyAuthError,
    SpotifyNoActiveDeviceError,
    SpotifyPremiumRequiredError,
    SpotifyProvider,
    SpotifyProviderError,
)

logger = logging.getLogger(__name__)

_MAX_CREDENTIAL_LENGTH = 200
_STATE_TTL = timedelta(minutes=10)

# Playback status + control only — no library/playlist scopes, matching
# this feature's own scope (see docs/features/025_Spotify.md).
SCOPES = [
    "user-read-playback-state",
    "user-modify-playback-state",
    "user-read-currently-playing",
]


class SpotifyUnavailable(Exception):
    """Not configured (missing client credentials, no connected account,
    or no redirect URI), or the provider failed. Always fails soft —
    never raised past this module without being deliberately caught by a
    caller."""


class SpotifyService:
    def __init__(self, provider: SpotifyProvider, *, redirect_uri: str | None) -> None:
        self._provider = provider
        self._redirect_uri = redirect_uri
        self._pending_state: tuple[str, datetime] | None = None

    def get_authorize_url(self, client_id: str | None) -> str:
        if not client_id:
            raise SpotifyUnavailable(
                "Spotify isn't configured — add your app's client ID and secret in Settings."
            )
        if not self._redirect_uri:
            raise SpotifyUnavailable(
                "Spotify isn't configured — SPOTIFY_REDIRECT_URI isn't set for this deployment."
            )
        state = secrets.token_urlsafe(24)
        self._pending_state = (state, datetime.now(UTC) + _STATE_TTL)
        return self._provider.build_authorize_url(
            client_id=client_id,
            redirect_uri=self._redirect_uri,
            state=state,
            scopes=SCOPES,
        )

    def exchange_code(
        self, client_id: str | None, client_secret: str | None, *, code: str, state: str
    ) -> str:
        """Returns the new `refresh_token` for the caller to store. Raises
        `SpotifyUnavailable` if credentials/redirect URI aren't
        configured, the `state` doesn't match (or has expired) the one
        `get_authorize_url` handed out, or the exchange itself fails."""
        if not client_id or not client_secret:
            raise SpotifyUnavailable(
                "Spotify isn't configured — add your app's client ID and secret in Settings."
            )
        if not self._redirect_uri:
            raise SpotifyUnavailable(
                "Spotify isn't configured — SPOTIFY_REDIRECT_URI isn't set for this deployment."
            )
        if not self._consume_valid_state(state):
            raise SpotifyUnavailable(
                "Spotify authorization request expired or was tampered with — try connecting again."
            )
        try:
            tokens = self._provider.exchange_code(
                client_id=client_id,
                client_secret=client_secret,
                redirect_uri=self._redirect_uri,
                code=code,
            )
        except SpotifyProviderError as exc:
            logger.exception("Spotify code exchange failed")
            raise SpotifyUnavailable(f"Spotify authorization failed: {exc}") from exc
        if not tokens.refresh_token:
            raise SpotifyUnavailable(
                "Spotify didn't return a refresh token — try connecting again."
            )
        return tokens.refresh_token

    def _consume_valid_state(self, state: str) -> bool:
        pending = self._pending_state
        self._pending_state = None
        if pending is None:
            return False
        expected_state, expires_at = pending
        if datetime.now(UTC) > expires_at:
            return False
        return secrets.compare_digest(expected_state, state)

    def get_playback(
        self, client_id: str | None, client_secret: str | None, refresh_token: str | None
    ) -> PlaybackState | None:
        access_token = self._access_token(client_id, client_secret, refresh_token)
        try:
            return self._provider.get_playback(access_token=access_token)
        except SpotifyProviderError as exc:
            raise self._to_unavailable(exc) from exc

    def play(
        self, client_id: str | None, client_secret: str | None, refresh_token: str | None
    ) -> None:
        self._run_command(client_id, client_secret, refresh_token, self._provider.play)

    def pause(
        self, client_id: str | None, client_secret: str | None, refresh_token: str | None
    ) -> None:
        self._run_command(client_id, client_secret, refresh_token, self._provider.pause)

    def next_track(
        self, client_id: str | None, client_secret: str | None, refresh_token: str | None
    ) -> None:
        self._run_command(client_id, client_secret, refresh_token, self._provider.next_track)

    def previous_track(
        self, client_id: str | None, client_secret: str | None, refresh_token: str | None
    ) -> None:
        self._run_command(client_id, client_secret, refresh_token, self._provider.previous_track)

    def _run_command(
        self,
        client_id: str | None,
        client_secret: str | None,
        refresh_token: str | None,
        command: Callable[..., None],
    ) -> None:
        access_token = self._access_token(client_id, client_secret, refresh_token)
        try:
            command(access_token=access_token)
        except SpotifyProviderError as exc:
            raise self._to_unavailable(exc) from exc

    def _access_token(
        self, client_id: str | None, client_secret: str | None, refresh_token: str | None
    ) -> str:
        if not client_id or not client_secret:
            raise SpotifyUnavailable(
                "Spotify isn't configured — add your app's client ID and secret in Settings."
            )
        if not refresh_token:
            raise SpotifyUnavailable("Spotify isn't connected — connect your account in Settings.")
        validated_refresh_token = validate_short_text(
            refresh_token, "refresh_token", max_length=2000
        )
        try:
            tokens = self._provider.refresh_access_token(
                client_id=client_id,
                client_secret=client_secret,
                refresh_token=validated_refresh_token,
            )
        except SpotifyProviderError as exc:
            raise self._to_unavailable(exc) from exc
        return tokens.access_token

    def _to_unavailable(self, exc: SpotifyProviderError) -> SpotifyUnavailable:
        if isinstance(exc, SpotifyNoActiveDeviceError):
            return SpotifyUnavailable(str(exc))
        if isinstance(exc, SpotifyPremiumRequiredError):
            return SpotifyUnavailable(str(exc))
        if isinstance(exc, SpotifyAuthError):
            return SpotifyUnavailable(str(exc))
        logger.exception("Spotify provider failed")
        return SpotifyUnavailable(f"Spotify request failed: {exc}")
