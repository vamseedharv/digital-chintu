"""Photo Frame slideshow (027_Photo_Frame): a status endpoint (also
reporting the configured slide interval, since the frontend's rotation
timer needs it), the photo listing, and the actual image bytes. Mirrors
search.py's status+action split and its `SearchUnavailable` -> `503`
pattern. No secrets/Settings are involved at all — `PHOTO_FRAME_DIRECTORY`
is an env-only deployment path, not a per-request DB value, so (unlike
weather.py/youtube.py) nothing here needs `Depends(get_secrets_service)`
or `Depends(get_settings_service)`.
"""

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel

from app.core.config import get_settings
from app.domain.photos import Photo
from app.services.photo_service import PhotoService, PhotoUnavailable

router = APIRouter()


class PhotoStatusResponse(BaseModel):
    available: bool
    slide_seconds: float


class PhotoResponse(BaseModel):
    id: str


class PhotoListResponse(BaseModel):
    photos: list[PhotoResponse]


def _to_response(photo: Photo) -> PhotoResponse:
    return PhotoResponse(id=photo.id)


@router.get("/photos/status", response_model=PhotoStatusResponse)
def get_photo_status(request: Request) -> PhotoStatusResponse:
    service: PhotoService = request.app.state.photo_service
    return PhotoStatusResponse(
        available=service.available, slide_seconds=get_settings().photo_frame_slide_seconds
    )


@router.get("/photos", response_model=PhotoListResponse)
def list_photos(request: Request) -> PhotoListResponse:
    service: PhotoService = request.app.state.photo_service
    try:
        photos = service.list_photos()
    except PhotoUnavailable as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    return PhotoListResponse(photos=[_to_response(photo) for photo in photos])


@router.get("/photos/{photo_id}/image")
def get_photo_image(photo_id: str, request: Request) -> FileResponse:
    service: PhotoService = request.app.state.photo_service
    try:
        path = service.resolve_path(photo_id)
    except PhotoUnavailable as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    if path is None:
        raise HTTPException(status_code=404, detail="Photo not found")
    return FileResponse(path)
