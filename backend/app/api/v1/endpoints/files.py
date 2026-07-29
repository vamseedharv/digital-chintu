"""Sandboxed file manager (035_File_Manager): browse/upload/delete files
under a single operator-configured directory. Mirrors photos.py's
status+action split and its `PhotoUnavailable` -> `503` pattern.
`FILE_MANAGER_ROOT` is an env-only deployment path, not a per-request DB
value, so (unlike weather.py/youtube.py) nothing here needs
`Depends(get_secrets_service)`/`Depends(get_settings_service)`.

Every path/filename ever reaches the filesystem only through
`FileManagerService` -> `LocalDirectoryFileProvider`'s `_safe_join` — see
that module's own "Security" docstring. This module's own job is just
translating outcomes to HTTP status codes, never touching a filesystem
path itself.
"""

from datetime import datetime

from fastapi import APIRouter, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel

from app.domain.files import FileEntry
from app.services.file_manager_service import (
    DirectoryNotFound,
    FileAlreadyExists,
    FileManagerService,
    FileManagerUnavailable,
    FileTooLarge,
    InvalidFilename,
)

router = APIRouter()

# Read in fixed-size chunks rather than trusting the client-sent
# Content-Length header (which a request can simply lie about) — the
# actual enforcement is "how many bytes did we really read", checked
# after every chunk.
_READ_CHUNK_BYTES = 1024 * 1024


class FileStatusResponse(BaseModel):
    available: bool
    max_upload_bytes: int


class FileEntryResponse(BaseModel):
    path: str
    name: str
    is_directory: bool
    size_bytes: int | None
    modified_at: datetime


class FileListResponse(BaseModel):
    path: str
    entries: list[FileEntryResponse]


def _to_response(entry: FileEntry) -> FileEntryResponse:
    return FileEntryResponse(
        path=entry.path,
        name=entry.name,
        is_directory=entry.is_directory,
        size_bytes=entry.size_bytes,
        modified_at=entry.modified_at,
    )


async def _read_capped(upload: UploadFile, max_bytes: int) -> bytes | None:
    """Reads `upload`'s content, returning `None` the moment more than
    `max_bytes` has actually been read — never buffers past the limit,
    so an oversized upload can't be used to exhaust memory even before
    the 413 is returned."""
    chunks: list[bytes] = []
    total = 0
    while True:
        chunk = await upload.read(_READ_CHUNK_BYTES)
        if not chunk:
            break
        total += len(chunk)
        if total > max_bytes:
            return None
        chunks.append(chunk)
    return b"".join(chunks)


@router.get("/files/status", response_model=FileStatusResponse)
def get_file_manager_status(request: Request) -> FileStatusResponse:
    service: FileManagerService = request.app.state.file_manager_service
    return FileStatusResponse(
        available=service.available, max_upload_bytes=service.max_upload_bytes
    )


@router.get("/files", response_model=FileListResponse)
def list_files(request: Request, path: str = "") -> FileListResponse:
    service: FileManagerService = request.app.state.file_manager_service
    try:
        entries = service.list_dir(path)
    except FileManagerUnavailable as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    if entries is None:
        raise HTTPException(status_code=404, detail="Directory not found")
    return FileListResponse(path=path, entries=[_to_response(entry) for entry in entries])


@router.post("/files/upload", response_model=FileEntryResponse, status_code=201)
async def upload_file(
    request: Request,
    path: str = Form(""),
    file: UploadFile = File(...),
) -> FileEntryResponse:
    service: FileManagerService = request.app.state.file_manager_service
    if not service.available:
        raise HTTPException(status_code=503, detail="File Manager isn't configured.")

    content = await _read_capped(file, service.max_upload_bytes)
    if content is None:
        raise HTTPException(status_code=413, detail="Upload exceeds the size limit")
    if not file.filename:
        raise HTTPException(status_code=422, detail="A filename is required")

    try:
        entry = service.upload_file(path, file.filename, content)
    except FileManagerUnavailable as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except InvalidFilename as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except FileTooLarge as exc:
        raise HTTPException(status_code=413, detail=str(exc)) from exc
    except DirectoryNotFound as exc:
        raise HTTPException(status_code=404, detail=f"Directory not found: {exc}") from exc
    except FileAlreadyExists as exc:
        raise HTTPException(status_code=409, detail=f"A file already exists at: {exc}") from exc
    return _to_response(entry)


@router.delete("/files", status_code=204, response_model=None)
def delete_file(request: Request, path: str) -> None:
    service: FileManagerService = request.app.state.file_manager_service
    try:
        deleted = service.delete_file(path)
    except FileManagerUnavailable as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    if not deleted:
        raise HTTPException(status_code=404, detail="File not found")


@router.get("/files/content")
def get_file_content(request: Request, path: str) -> FileResponse:
    service: FileManagerService = request.app.state.file_manager_service
    try:
        resolved = service.resolve_file(path)
    except FileManagerUnavailable as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    if resolved is None:
        raise HTTPException(status_code=404, detail="File not found")
    return FileResponse(resolved)
