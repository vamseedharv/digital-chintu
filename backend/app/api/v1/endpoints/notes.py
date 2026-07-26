"""Notes: create/list/update/delete, with an optional `?q=` in-app search
filter. See docs/features/021_Notes.md.

`title` is optional and clearable, same "model_fields_set distinguishes
omitted from explicit-null" approach `019_Todo`'s `due_at`/
`020_Shopping_List`'s `quantity` use for the identical reason.
"""

from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, field_validator

from app.api.v1.deps import get_note_service
from app.core.validation import validate_short_text
from app.domain.notes import Note
from app.services.note_service import NoteService

router = APIRouter()

_MAX_TITLE_LENGTH = 200
_MAX_BODY_LENGTH = 10_000


class NoteResponse(BaseModel):
    id: int
    title: str | None
    body: str
    created_at: datetime
    updated_at: datetime


class NoteListResponse(BaseModel):
    notes: list[NoteResponse]


class NoteCreate(BaseModel):
    title: str | None = None
    body: str

    @field_validator("body")
    @classmethod
    def _valid_body(cls, value: str) -> str:
        return validate_short_text(value, "body", max_length=_MAX_BODY_LENGTH)


class NoteUpdate(BaseModel):
    """Partial update — omitted fields are left unchanged, same
    convention `TodoUpdate`/`ShoppingItemUpdate` already use. `title` can
    also be explicitly *cleared* (`{"title": null}`) — see
    `_title_from_body`. `body`, unlike `title`, is never clearable — a
    note with no content isn't a note — so `{"body": null}` is simply
    "leave the body unchanged", not "clear it"."""

    title: str | None = None
    body: str | None = None

    @field_validator("body")
    @classmethod
    def _valid_body(cls, value: str | None) -> str | None:
        return (
            validate_short_text(value, "body", max_length=_MAX_BODY_LENGTH)
            if value is not None
            else value
        )


def _title_from_body(body: NoteUpdate) -> tuple[str | None, bool]:
    provided = "title" in body.model_fields_set
    return body.title, provided


def _to_response(note: Note) -> NoteResponse:
    return NoteResponse(
        id=note.id, title=note.title, body=note.body, created_at=note.created_at,
        updated_at=note.updated_at,
    )


@router.get("/notes", response_model=NoteListResponse)
def list_notes(
    q: str | None = Query(default=None, max_length=200),
    service: NoteService = Depends(get_note_service),
) -> NoteListResponse:
    return NoteListResponse(notes=[_to_response(n) for n in service.list_notes(query=q)])


@router.post("/notes", response_model=NoteResponse, status_code=201)
def create_note(
    body: NoteCreate,
    service: NoteService = Depends(get_note_service),
) -> NoteResponse:
    try:
        note = service.create_note(title=body.title, body=body.body)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return _to_response(note)


@router.get("/notes/{note_id}", response_model=NoteResponse)
def get_note(note_id: int, service: NoteService = Depends(get_note_service)) -> NoteResponse:
    note = service.get_note(note_id)
    if note is None:
        raise HTTPException(status_code=404, detail=f"No note found with id {note_id}")
    return _to_response(note)


@router.patch("/notes/{note_id}", response_model=NoteResponse)
def update_note(
    note_id: int,
    body: NoteUpdate,
    service: NoteService = Depends(get_note_service),
) -> NoteResponse:
    title, title_provided = _title_from_body(body)
    try:
        note = service.update_note(
            note_id, title=title, title_provided=title_provided, body=body.body
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    if note is None:
        raise HTTPException(status_code=404, detail=f"No note found with id {note_id}")
    return _to_response(note)


@router.delete("/notes/{note_id}", status_code=204, response_model=None)
def delete_note(note_id: int, service: NoteService = Depends(get_note_service)) -> None:
    if not service.delete_note(note_id):
        raise HTTPException(status_code=404, detail=f"No note found with id {note_id}")
