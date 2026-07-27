"""Spotify playback control (025_Spotify): a status endpoint, the OAuth
handshake (authorize + callback), a disconnect action, credential
write/clear endpoints, and playback status/control. All three
credentials involved (client ID, client secret, refresh token) are
Secrets (see app/services/secrets_service.py), never Settings — none of
them is ever read back in plaintext through any endpoint here, mirroring
weather.py's own api-key endpoints and
docs/architecture/06_SECURITY.md's "Secrets management" section.

`/spotify/callback` is the one endpoint in this module that isn't a
JSON API — it's where Spotify's own authorization server redirects the
user's browser back to after they approve/deny access, so it always
responds with an HTTP redirect (never JSON, never an error the browser
would show raw) back to the dashboard's Settings page, flagged with a
`?spotify=connected` or `?spotify=error` query parameter for the
frontend to show a friendly message.
"""

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import RedirectResponse
from pydantic import BaseModel, field_validator

from app.api.v1.deps import get_secrets_service
from app.core.validation import validate_short_text
from app.domain.spotify import PlaybackState
from app.services.secrets_service import SecretsService, SecretsUnavailable
from app.services.spotify_service import SpotifyService, SpotifyUnavailable

router = APIRouter()

# Secret names in SecretsService's generic store — not SettingKeys, since
# none of these may ever live in the plain-text settings table (see this
# module's own docstring).
SPOTIFY_CLIENT_ID_SECRET_NAME = "spotify_client_id"
SPOTIFY_CLIENT_SECRET_SECRET_NAME = "spotify_client_secret"
SPOTIFY_REFRESH_TOKEN_SECRET_NAME = "spotify_refresh_token"

_MAX_CREDENTIAL_LENGTH = 200


class SpotifyStatusResponse(BaseModel):
    configured: bool
    connected: bool


class SpotifyCredentialsUpdate(BaseModel):
    client_id: str
    client_secret: str

    @field_validator("client_id", "client_secret")
    @classmethod
    def _not_blank(cls, value: str) -> str:
        return validate_short_text(value, "credential", max_length=_MAX_CREDENTIAL_LENGTH)


class SpotifyCredentialsStatusResponse(BaseModel):
    configured: bool


class SpotifyAuthorizeUrlResponse(BaseModel):
    authorize_url: str


class PlaybackStateResponse(BaseModel):
    is_playing: bool
    track_name: str | None
    artist_name: str | None
    album_name: str | None
    album_art_url: str | None
    progress_ms: int | None
    duration_ms: int | None
    device_name: str | None


def _to_response(state: PlaybackState) -> PlaybackStateResponse:
    return PlaybackStateResponse(
        is_playing=state.is_playing,
        track_name=state.track_name,
        artist_name=state.artist_name,
        album_name=state.album_name,
        album_art_url=state.album_art_url,
        progress_ms=state.progress_ms,
        duration_ms=state.duration_ms,
        device_name=state.device_name,
    )


def _configured(secrets_service: SecretsService) -> bool:
    """Whether app credentials are *stored* — not whether they're
    currently valid (mirrors weather.py's own `_has_api_key`)."""
    names = secrets_service.list_secret_names()
    return SPOTIFY_CLIENT_ID_SECRET_NAME in names and SPOTIFY_CLIENT_SECRET_SECRET_NAME in names


def _connected(secrets_service: SecretsService) -> bool:
    return SPOTIFY_REFRESH_TOKEN_SECRET_NAME in secrets_service.list_secret_names()


def _get_secret_or_none(secrets_service: SecretsService, name: str) -> str | None:
    try:
        return secrets_service.get_secret(name)
    except SecretsUnavailable:
        return None


@router.get("/spotify/status", response_model=SpotifyStatusResponse)
def get_spotify_status(
    secrets_service: SecretsService = Depends(get_secrets_service),
) -> SpotifyStatusResponse:
    return SpotifyStatusResponse(
        configured=_configured(secrets_service), connected=_connected(secrets_service)
    )


@router.put("/spotify/credentials", response_model=SpotifyCredentialsStatusResponse)
def set_spotify_credentials(
    body: SpotifyCredentialsUpdate,
    secrets_service: SecretsService = Depends(get_secrets_service),
) -> SpotifyCredentialsStatusResponse:
    try:
        secrets_service.set_secret(SPOTIFY_CLIENT_ID_SECRET_NAME, body.client_id)
        secrets_service.set_secret(SPOTIFY_CLIENT_SECRET_SECRET_NAME, body.client_secret)
    except SecretsUnavailable as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    return SpotifyCredentialsStatusResponse(configured=True)


@router.delete("/spotify/credentials", status_code=204, response_model=None)
def delete_spotify_credentials(
    secrets_service: SecretsService = Depends(get_secrets_service),
) -> None:
    # Resetting the app registration invalidates any existing connection
    # too — idempotent, same reasoning as weather.py's own delete-api-key.
    secrets_service.delete_secret(SPOTIFY_CLIENT_ID_SECRET_NAME)
    secrets_service.delete_secret(SPOTIFY_CLIENT_SECRET_SECRET_NAME)
    secrets_service.delete_secret(SPOTIFY_REFRESH_TOKEN_SECRET_NAME)


@router.delete("/spotify/disconnect", status_code=204, response_model=None)
def disconnect_spotify(
    secrets_service: SecretsService = Depends(get_secrets_service),
) -> None:
    # Unlinks the connected account only — keeps the app's client ID/
    # secret so reconnecting doesn't require re-entering them. Full reset
    # (including the app registration) is DELETE /spotify/credentials
    # above. Idempotent.
    secrets_service.delete_secret(SPOTIFY_REFRESH_TOKEN_SECRET_NAME)


@router.get("/spotify/authorize", response_model=SpotifyAuthorizeUrlResponse)
def get_authorize_url(
    request: Request,
    secrets_service: SecretsService = Depends(get_secrets_service),
) -> SpotifyAuthorizeUrlResponse:
    spotify_service: SpotifyService = request.app.state.spotify_service
    try:
        client_id = _get_secret_or_none(secrets_service, SPOTIFY_CLIENT_ID_SECRET_NAME)
        authorize_url = spotify_service.get_authorize_url(client_id)
    except SpotifyUnavailable as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    return SpotifyAuthorizeUrlResponse(authorize_url=authorize_url)


@router.get("/spotify/callback", response_model=None)
def spotify_callback(
    request: Request,
    code: str | None = Query(default=None),
    state: str | None = Query(default=None),
    error: str | None = Query(default=None),
    secrets_service: SecretsService = Depends(get_secrets_service),
) -> RedirectResponse:
    frontend_url = request.app.state.spotify_frontend_redirect_url
    if error or not code or not state:
        return RedirectResponse(f"{frontend_url}?spotify=error")

    spotify_service: SpotifyService = request.app.state.spotify_service
    client_id = _get_secret_or_none(secrets_service, SPOTIFY_CLIENT_ID_SECRET_NAME)
    client_secret = _get_secret_or_none(secrets_service, SPOTIFY_CLIENT_SECRET_SECRET_NAME)
    try:
        refresh_token = spotify_service.exchange_code(
            client_id, client_secret, code=code, state=state
        )
        secrets_service.set_secret(SPOTIFY_REFRESH_TOKEN_SECRET_NAME, refresh_token)
    except (SpotifyUnavailable, SecretsUnavailable):
        return RedirectResponse(f"{frontend_url}?spotify=error")
    return RedirectResponse(f"{frontend_url}?spotify=connected")


def _credentials(
    secrets_service: SecretsService,
) -> tuple[str | None, str | None, str | None]:
    return (
        _get_secret_or_none(secrets_service, SPOTIFY_CLIENT_ID_SECRET_NAME),
        _get_secret_or_none(secrets_service, SPOTIFY_CLIENT_SECRET_SECRET_NAME),
        _get_secret_or_none(secrets_service, SPOTIFY_REFRESH_TOKEN_SECRET_NAME),
    )


@router.get("/spotify/playback", response_model=PlaybackStateResponse | None)
def get_playback(
    request: Request,
    secrets_service: SecretsService = Depends(get_secrets_service),
) -> PlaybackStateResponse | None:
    spotify_service: SpotifyService = request.app.state.spotify_service
    client_id, client_secret, refresh_token = _credentials(secrets_service)
    try:
        state = spotify_service.get_playback(client_id, client_secret, refresh_token)
    except SpotifyUnavailable as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    return _to_response(state) if state is not None else None


@router.post("/spotify/playback/play", status_code=204, response_model=None)
def play(request: Request, secrets_service: SecretsService = Depends(get_secrets_service)) -> None:
    spotify_service: SpotifyService = request.app.state.spotify_service
    client_id, client_secret, refresh_token = _credentials(secrets_service)
    try:
        spotify_service.play(client_id, client_secret, refresh_token)
    except SpotifyUnavailable as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@router.post("/spotify/playback/pause", status_code=204, response_model=None)
def pause(request: Request, secrets_service: SecretsService = Depends(get_secrets_service)) -> None:
    spotify_service: SpotifyService = request.app.state.spotify_service
    client_id, client_secret, refresh_token = _credentials(secrets_service)
    try:
        spotify_service.pause(client_id, client_secret, refresh_token)
    except SpotifyUnavailable as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@router.post("/spotify/playback/next", status_code=204, response_model=None)
def next_track(
    request: Request, secrets_service: SecretsService = Depends(get_secrets_service)
) -> None:
    spotify_service: SpotifyService = request.app.state.spotify_service
    client_id, client_secret, refresh_token = _credentials(secrets_service)
    try:
        spotify_service.next_track(client_id, client_secret, refresh_token)
    except SpotifyUnavailable as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@router.post("/spotify/playback/previous", status_code=204, response_model=None)
def previous_track(
    request: Request, secrets_service: SecretsService = Depends(get_secrets_service)
) -> None:
    spotify_service: SpotifyService = request.app.state.spotify_service
    client_id, client_secret, refresh_token = _credentials(secrets_service)
    try:
        spotify_service.previous_track(client_id, client_secret, refresh_token)
    except SpotifyUnavailable as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
