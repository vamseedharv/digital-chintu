"""YouTube search (026_YouTube): a status endpoint, the search call
itself, and dedicated write/clear endpoints for the Data API key. The
API key is a Secret (see app/services/secrets_service.py), never a
plain Setting, so it's never read back in plaintext through any
endpoint here — see docs/architecture/06_SECURITY.md's "Secrets
management" section. Mirrors weather.py's status+action split and its
`WeatherUnavailable` -> `503` pattern exactly; unlike Weather, there is
no paired Setting (no per-household "location"-like value) — the API
key is this feature's entire configuration surface, the query itself is
per-request input, not stored.
"""

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, field_validator

from app.api.v1.deps import get_secrets_service
from app.core.validation import validate_short_text
from app.domain.youtube import VideoResult
from app.services.secrets_service import SecretsService, SecretsUnavailable
from app.services.youtube_service import YouTubeService, YouTubeUnavailable

router = APIRouter()

# The Secret's name in SecretsService's generic store — not a SettingKey,
# since an API key must never live in the plain-text settings table (see
# this module's own docstring).
YOUTUBE_API_KEY_SECRET_NAME = "youtube_api_key"

_MAX_API_KEY_LENGTH = 200
_MAX_QUERY_LENGTH = 200


class YouTubeStatusResponse(BaseModel):
    available: bool


class YouTubeSearchRequest(BaseModel):
    query: str

    @field_validator("query")
    @classmethod
    def _valid_query(cls, value: str) -> str:
        return validate_short_text(value, "query", max_length=_MAX_QUERY_LENGTH)


class VideoResultResponse(BaseModel):
    video_id: str
    title: str
    channel_title: str
    thumbnail_url: str
    published_at: str


class YouTubeSearchResponse(BaseModel):
    query: str
    results: list[VideoResultResponse]


class YouTubeApiKeyUpdate(BaseModel):
    api_key: str

    @field_validator("api_key")
    @classmethod
    def _valid_api_key(cls, value: str) -> str:
        return validate_short_text(value, "api_key", max_length=_MAX_API_KEY_LENGTH)


class YouTubeApiKeyStatusResponse(BaseModel):
    configured: bool


def _to_response(result: VideoResult) -> VideoResultResponse:
    return VideoResultResponse(
        video_id=result.video_id,
        title=result.title,
        channel_title=result.channel_title,
        thumbnail_url=result.thumbnail_url,
        published_at=result.published_at,
    )


def _has_api_key(secrets_service: SecretsService) -> bool:
    """Whether an API key is *stored* — not whether it's currently
    decryptable (mirrors weather.py's own `_has_api_key`)."""
    return YOUTUBE_API_KEY_SECRET_NAME in secrets_service.list_secret_names()


@router.get("/youtube/status", response_model=YouTubeStatusResponse)
def get_youtube_status(
    secrets_service: SecretsService = Depends(get_secrets_service),
) -> YouTubeStatusResponse:
    return YouTubeStatusResponse(available=_has_api_key(secrets_service))


@router.post("/youtube/search", response_model=YouTubeSearchResponse)
def search_youtube(
    body: YouTubeSearchRequest,
    request: Request,
    secrets_service: SecretsService = Depends(get_secrets_service),
) -> YouTubeSearchResponse:
    youtube_service: YouTubeService = request.app.state.youtube_service
    try:
        api_key = secrets_service.get_secret(YOUTUBE_API_KEY_SECRET_NAME)
    except SecretsUnavailable as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    try:
        results = youtube_service.search(body.query, api_key)
    except YouTubeUnavailable as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    return YouTubeSearchResponse(query=body.query, results=[_to_response(r) for r in results])


@router.put("/youtube/api-key", response_model=YouTubeApiKeyStatusResponse)
def set_youtube_api_key(
    body: YouTubeApiKeyUpdate,
    secrets_service: SecretsService = Depends(get_secrets_service),
) -> YouTubeApiKeyStatusResponse:
    try:
        secrets_service.set_secret(YOUTUBE_API_KEY_SECRET_NAME, body.api_key)
    except SecretsUnavailable as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    return YouTubeApiKeyStatusResponse(configured=True)


@router.delete("/youtube/api-key", status_code=204, response_model=None)
def delete_youtube_api_key(
    secrets_service: SecretsService = Depends(get_secrets_service),
) -> None:
    # Idempotent, same reasoning as app/api/v1/endpoints/secrets.py's own
    # generic delete_secret — clearing an already-unset key isn't an
    # error.
    secrets_service.delete_secret(YOUTUBE_API_KEY_SECRET_NAME)
