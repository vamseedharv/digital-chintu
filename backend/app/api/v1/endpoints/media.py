"""The unified media controller (028_Media_Controller): a single
now-playing snapshot and a single set of transport controls across
whichever backend-authoritative media source is currently active. See
app/domain/media.py's own docstring for why `026_YouTube` doesn't
participate here at all (its playback state is client-side only, no
backend truth to query) — the frontend's `useNowPlaying` hook is where
Spotify's response from this module gets reconciled with YouTube's own
client-only state.

Reuses `025_Spotify`'s own Secret names (see
app/api/v1/endpoints/spotify.py) rather than redefining them — the same
three credentials, just resolved here to build a `SpotifyMediaSource`
instead of calling `SpotifyService` directly. No new Secret or Setting
is introduced by this feature.
"""

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel

from app.api.v1.deps import get_secrets_service
from app.api.v1.endpoints.spotify import (
    SPOTIFY_CLIENT_ID_SECRET_NAME,
    SPOTIFY_CLIENT_SECRET_SECRET_NAME,
    SPOTIFY_REFRESH_TOKEN_SECRET_NAME,
)
from app.core.media.spotify_media_source import SpotifyMediaSource
from app.domain.media import MediaSource, NowPlaying
from app.services.media_controller_service import MediaControllerService, MediaControllerUnavailable
from app.services.secrets_service import SecretsService, SecretsUnavailable

router = APIRouter()


class NowPlayingResponse(BaseModel):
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


def _to_response(now_playing: NowPlaying) -> NowPlayingResponse:
    return NowPlayingResponse(
        source_id=now_playing.source_id,
        source_label=now_playing.source_label,
        title=now_playing.title,
        subtitle=now_playing.subtitle,
        artwork_url=now_playing.artwork_url,
        is_playing=now_playing.is_playing,
        supports_play=now_playing.supports_play,
        supports_pause=now_playing.supports_pause,
        supports_next=now_playing.supports_next,
        supports_previous=now_playing.supports_previous,
    )


def _get_secret_or_none(secrets_service: SecretsService, name: str) -> str | None:
    try:
        return secrets_service.get_secret(name)
    except SecretsUnavailable:
        return None


def _build_sources(request: Request, secrets_service: SecretsService) -> list[MediaSource]:
    """Every backend-authoritative source that's currently fully
    configured — today, at most one (Spotify). A source missing any of
    its required credentials is simply left out, the same "not
    configured" fail-soft posture every other Phase 5 feature already
    uses, rather than constructing a source that would only fail on its
    first real call."""
    sources: list[MediaSource] = []
    client_id = _get_secret_or_none(secrets_service, SPOTIFY_CLIENT_ID_SECRET_NAME)
    client_secret = _get_secret_or_none(secrets_service, SPOTIFY_CLIENT_SECRET_SECRET_NAME)
    refresh_token = _get_secret_or_none(secrets_service, SPOTIFY_REFRESH_TOKEN_SECRET_NAME)
    if client_id and client_secret and refresh_token:
        sources.append(
            SpotifyMediaSource(
                request.app.state.spotify_service,
                client_id=client_id,
                client_secret=client_secret,
                refresh_token=refresh_token,
            )
        )
    return sources


@router.get("/media/now-playing", response_model=NowPlayingResponse | None)
def get_now_playing(
    request: Request,
    secrets_service: SecretsService = Depends(get_secrets_service),
) -> NowPlayingResponse | None:
    controller = MediaControllerService(_build_sources(request, secrets_service))
    now_playing = controller.get_now_playing()
    return _to_response(now_playing) if now_playing is not None else None


@router.post("/media/play", status_code=204, response_model=None)
def play(
    request: Request, secrets_service: SecretsService = Depends(get_secrets_service)
) -> None:
    controller = MediaControllerService(_build_sources(request, secrets_service))
    try:
        controller.play()
    except MediaControllerUnavailable as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@router.post("/media/pause", status_code=204, response_model=None)
def pause(
    request: Request, secrets_service: SecretsService = Depends(get_secrets_service)
) -> None:
    controller = MediaControllerService(_build_sources(request, secrets_service))
    try:
        controller.pause()
    except MediaControllerUnavailable as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@router.post("/media/next", status_code=204, response_model=None)
def next_track(
    request: Request, secrets_service: SecretsService = Depends(get_secrets_service)
) -> None:
    controller = MediaControllerService(_build_sources(request, secrets_service))
    try:
        controller.next_track()
    except MediaControllerUnavailable as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@router.post("/media/previous", status_code=204, response_model=None)
def previous_track(
    request: Request, secrets_service: SecretsService = Depends(get_secrets_service)
) -> None:
    controller = MediaControllerService(_build_sources(request, secrets_service))
    try:
        controller.previous_track()
    except MediaControllerUnavailable as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
