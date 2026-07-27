"""Real Spotify Accounts + Web API adapter (025_Spotify) — the app's
first OAuth (Authorization Code flow) integration. See
docs/features/025_Spotify.md's "Provider decision" for why this is the
only real option (there is no alternative playback-control API), and for
the verified, current (as of this feature's implementation) Spotify
platform constraints this adapter has to work within:

- Playback *control* (play/pause/next/previous) requires the connected
  account to have Spotify Premium — Spotify's own `PREMIUM_REQUIRED`
  error, not something this adapter can work around.
- A Spotify Developer Dashboard app in "Development Mode" (the only mode
  a self-hosted hobby project can realistically use — Extended Quota now
  requires a registered business with 250k+ monthly active users) also
  now requires its *owner* to have Spotify Premium, and only allows up to
  5 explicitly allow-listed Spotify accounts to authorize against it.
  Both are exactly the kind of external, provider-side constraint
  023_Weather/024_News's own "verify current terms before committing"
  discipline exists to catch and document rather than assume away.

`transport` is injectable (defaults to `None`, meaning "use httpx's real
network transport") so tests can pass an `httpx.MockTransport` instead of
hitting the live API — the same precedent
app/core/weather/openweathermap_provider.py/app/core/news/rss_provider.py
already set for themselves.
"""

import base64
from typing import Any, cast
from urllib.parse import urlencode

import httpx

from app.domain.spotify import (
    PlaybackState,
    SpotifyAuthError,
    SpotifyNoActiveDeviceError,
    SpotifyPremiumRequiredError,
    SpotifyProviderError,
    SpotifyTokens,
)

_ACCOUNTS_BASE_URL = "https://accounts.spotify.com"
_API_BASE_URL = "https://api.spotify.com/v1"


def _basic_auth_header(client_id: str, client_secret: str) -> str:
    raw = f"{client_id}:{client_secret}".encode()
    return f"Basic {base64.b64encode(raw).decode('ascii')}"


class SpotifyApiProvider:
    """Implements `app.domain.spotify.SpotifyProvider`."""

    def __init__(
        self,
        *,
        timeout_seconds: float = 10.0,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        self._timeout_seconds = timeout_seconds
        self._transport = transport

    def build_authorize_url(
        self, *, client_id: str, redirect_uri: str, state: str, scopes: list[str]
    ) -> str:
        query = urlencode(
            {
                "client_id": client_id,
                "response_type": "code",
                "redirect_uri": redirect_uri,
                "scope": " ".join(scopes),
                "state": state,
            }
        )
        return f"{_ACCOUNTS_BASE_URL}/authorize?{query}"

    def exchange_code(
        self, *, client_id: str, client_secret: str, redirect_uri: str, code: str
    ) -> SpotifyTokens:
        payload = self._token_request(
            client_id,
            client_secret,
            {
                "grant_type": "authorization_code",
                "code": code,
                "redirect_uri": redirect_uri,
            },
        )
        return SpotifyTokens(
            access_token=str(payload["access_token"]),
            refresh_token=cast(str | None, payload.get("refresh_token")),
            expires_in=int(payload["expires_in"]),
        )

    def refresh_access_token(
        self, *, client_id: str, client_secret: str, refresh_token: str
    ) -> SpotifyTokens:
        payload = self._token_request(
            client_id,
            client_secret,
            {"grant_type": "refresh_token", "refresh_token": refresh_token},
        )
        return SpotifyTokens(
            access_token=str(payload["access_token"]),
            # Spotify doesn't always rotate the refresh token on a
            # refresh call — `None` here means "keep using the one you
            # already had" (see app/services/spotify_service.py).
            refresh_token=cast(str | None, payload.get("refresh_token")),
            expires_in=int(payload["expires_in"]),
        )

    def _token_request(
        self, client_id: str, client_secret: str, data: dict[str, str]
    ) -> dict[str, Any]:
        try:
            with httpx.Client(timeout=self._timeout_seconds, transport=self._transport) as client:
                response = client.post(
                    f"{_ACCOUNTS_BASE_URL}/api/token",
                    data=data,
                    headers={"Authorization": _basic_auth_header(client_id, client_secret)},
                )
                if response.status_code in (400, 401):
                    raise SpotifyAuthError(
                        f"Spotify rejected the request (HTTP {response.status_code}) — "
                        "check the client ID/secret or reconnect your account."
                    )
                response.raise_for_status()
                return cast(dict[str, Any], response.json())
        except (httpx.HTTPError, ValueError) as exc:
            raise SpotifyProviderError(f"Spotify token request failed: {exc}") from exc

    def get_playback(self, *, access_token: str) -> PlaybackState | None:
        response = self._api_request("GET", "/me/player", access_token)
        if response.status_code == 204 or not response.content:
            return None
        try:
            payload = cast(dict[str, Any], response.json())
        except ValueError as exc:
            raise SpotifyProviderError(f"Malformed Spotify playback response: {exc}") from exc
        return self._parse_playback(payload)

    def _parse_playback(self, payload: dict[str, Any]) -> PlaybackState | None:
        item = payload.get("item")
        device = payload.get("device") or {}
        if item is None:
            return PlaybackState(
                is_playing=bool(payload.get("is_playing", False)),
                track_name=None,
                artist_name=None,
                album_name=None,
                album_art_url=None,
                progress_ms=None,
                duration_ms=None,
                device_name=cast(str | None, device.get("name")),
            )
        artists = item.get("artists") or []
        album = item.get("album") or {}
        images = album.get("images") or []
        return PlaybackState(
            is_playing=bool(payload.get("is_playing", False)),
            track_name=cast(str | None, item.get("name")),
            artist_name=", ".join(str(artist.get("name", "")) for artist in artists) or None,
            album_name=cast(str | None, album.get("name")),
            album_art_url=str(images[0]["url"]) if images else None,
            progress_ms=cast(int | None, payload.get("progress_ms")),
            duration_ms=cast(int | None, item.get("duration_ms")),
            device_name=cast(str | None, device.get("name")),
        )

    def play(self, *, access_token: str) -> None:
        self._playback_command("PUT", "/me/player/play", access_token)

    def pause(self, *, access_token: str) -> None:
        self._playback_command("PUT", "/me/player/pause", access_token)

    def next_track(self, *, access_token: str) -> None:
        self._playback_command("POST", "/me/player/next", access_token)

    def previous_track(self, *, access_token: str) -> None:
        self._playback_command("POST", "/me/player/previous", access_token)

    def _playback_command(self, method: str, path: str, access_token: str) -> None:
        response = self._api_request(method, path, access_token)
        if response.status_code == 404:
            raise SpotifyNoActiveDeviceError(
                "No active Spotify device — open Spotify on a device first."
            )
        if response.status_code == 403:
            raise SpotifyPremiumRequiredError(
                "Playback control requires a Spotify Premium account."
            )
        if response.status_code == 400:
            # 401 is already raised inside _api_request for every request,
            # not just this one — this only catches a malformed request.
            raise SpotifyAuthError(
                "Spotify rejected the request (HTTP 400) — reconnect your account."
            )
        try:
            response.raise_for_status()
        except httpx.HTTPError as exc:
            raise SpotifyProviderError(f"Spotify playback command failed: {exc}") from exc

    def _api_request(self, method: str, path: str, access_token: str) -> httpx.Response:
        try:
            with httpx.Client(timeout=self._timeout_seconds, transport=self._transport) as client:
                response = client.request(
                    method,
                    f"{_API_BASE_URL}{path}",
                    headers={"Authorization": f"Bearer {access_token}"},
                )
                if response.status_code == 401:
                    raise SpotifyAuthError(
                        "Spotify access token was rejected — reconnect your account."
                    )
                return response
        except httpx.HTTPError as exc:
            raise SpotifyProviderError(f"Spotify request failed: {exc}") from exc
