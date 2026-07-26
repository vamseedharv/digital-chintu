"""Todos: create/list/update/delete/complete. See docs/features/019_Todo.md.

"Complete" is a `PATCH` with `{"completed": true}` — same partial-update
shape `017_Reminders`/`018_Alarms`/`008_Settings` already established.

Unlike reminders, `due_at` is optional and clearable: a `PATCH` can set,
change, or clear it (`{"due_at": null}`), so this endpoint distinguishes
"the field was omitted" from "the field was explicitly sent as null" via
Pydantic's `model_fields_set` — see `_due_at_from_body` below.
"""

from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, field_validator

from app.api.v1.deps import get_todo_service
from app.core.validation import validate_short_text
from app.domain.todos import Todo
from app.services.todo_service import TodoService

router = APIRouter()

_MAX_TITLE_LENGTH = 200
_MAX_DESCRIPTION_LENGTH = 2000


def _validate_due_at(value: datetime) -> datetime:
    if value.tzinfo is None:
        raise ValueError("due_at must include a timezone offset (e.g. end with 'Z' or '+00:00')")
    return value.astimezone(UTC)


class TodoResponse(BaseModel):
    id: int
    title: str
    description: str | None
    due_at: datetime | None
    completed: bool
    created_at: datetime
    updated_at: datetime


class TodoListResponse(BaseModel):
    todos: list[TodoResponse]


class TodoCreate(BaseModel):
    title: str
    description: str | None = None
    due_at: datetime | None = None

    @field_validator("title")
    @classmethod
    def _valid_title(cls, value: str) -> str:
        return validate_short_text(value, "title", max_length=_MAX_TITLE_LENGTH)

    @field_validator("due_at")
    @classmethod
    def _valid_due_at(cls, value: datetime | None) -> datetime | None:
        return _validate_due_at(value) if value is not None else None


class TodoUpdate(BaseModel):
    """Partial update — omitted fields are left unchanged, same convention
    `ReminderUpdate`/`SettingsUpdate` already use. `due_at` is the one
    field that can also be explicitly *cleared* (`{"due_at": null}`) —
    see `_due_at_from_body` for how that's distinguished from omission."""

    title: str | None = None
    description: str | None = None
    due_at: datetime | None = None
    completed: bool | None = None

    @field_validator("title")
    @classmethod
    def _valid_title(cls, value: str | None) -> str | None:
        return (
            validate_short_text(value, "title", max_length=_MAX_TITLE_LENGTH)
            if value is not None
            else None
        )

    @field_validator("due_at")
    @classmethod
    def _valid_due_at(cls, value: datetime | None) -> datetime | None:
        return _validate_due_at(value) if value is not None else None


def _due_at_from_body(body: TodoUpdate) -> tuple[datetime | None, bool]:
    provided = "due_at" in body.model_fields_set
    return body.due_at, provided


def _to_response(todo: Todo) -> TodoResponse:
    return TodoResponse(
        id=todo.id,
        title=todo.title,
        description=todo.description,
        due_at=todo.due_at,
        completed=todo.completed,
        created_at=todo.created_at,
        updated_at=todo.updated_at,
    )


@router.get("/todos", response_model=TodoListResponse)
def list_todos(service: TodoService = Depends(get_todo_service)) -> TodoListResponse:
    return TodoListResponse(todos=[_to_response(t) for t in service.list_todos()])


@router.post("/todos", response_model=TodoResponse, status_code=201)
def create_todo(
    body: TodoCreate,
    service: TodoService = Depends(get_todo_service),
) -> TodoResponse:
    try:
        todo = service.create_todo(
            title=body.title, description=body.description, due_at=body.due_at
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return _to_response(todo)


@router.get("/todos/{todo_id}", response_model=TodoResponse)
def get_todo(todo_id: int, service: TodoService = Depends(get_todo_service)) -> TodoResponse:
    todo = service.get_todo(todo_id)
    if todo is None:
        raise HTTPException(status_code=404, detail=f"No todo found with id {todo_id}")
    return _to_response(todo)


@router.patch("/todos/{todo_id}", response_model=TodoResponse)
def update_todo(
    todo_id: int,
    body: TodoUpdate,
    service: TodoService = Depends(get_todo_service),
) -> TodoResponse:
    due_at, due_at_provided = _due_at_from_body(body)
    try:
        todo = service.update_todo(
            todo_id,
            title=body.title,
            description=body.description,
            due_at=due_at,
            due_at_provided=due_at_provided,
            completed=body.completed,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    if todo is None:
        raise HTTPException(status_code=404, detail=f"No todo found with id {todo_id}")
    return _to_response(todo)


@router.delete("/todos/{todo_id}", status_code=204, response_model=None)
def delete_todo(todo_id: int, service: TodoService = Depends(get_todo_service)) -> None:
    if not service.delete_todo(todo_id):
        raise HTTPException(status_code=404, detail=f"No todo found with id {todo_id}")
