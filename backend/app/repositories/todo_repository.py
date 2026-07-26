"""Data access for the todos table — plain reads/writes/deletes, no
business rules (validation lives in app/services/todo_service.py,
mirroring reminder_repository.py's/settings_repository.py's own split).

Same SQLite naive-round-trip wrinkle as every other `DateTime` column in
this app (see reminder_repository.py's module docstring for the full
explanation): a value stored as UTC-aware round-trips back out of the DB
as naive, so `_ensure_utc` re-attaches UTC tzinfo on every read.
"""

from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import TodoModel
from app.domain.todos import Todo


def _ensure_utc(value: datetime) -> datetime:
    return value if value.tzinfo is not None else value.replace(tzinfo=UTC)


def _to_domain(model: TodoModel) -> Todo:
    return Todo(
        id=model.id,
        title=model.title,
        description=model.description,
        due_at=_ensure_utc(model.due_at) if model.due_at is not None else None,
        completed=model.completed,
        created_at=_ensure_utc(model.created_at),
        updated_at=_ensure_utc(model.updated_at),
    )


class TodoRepository:
    def __init__(self, db: Session) -> None:
        self._db = db

    def create(
        self, *, title: str, description: str | None, due_at: datetime | None
    ) -> Todo:
        model = TodoModel(title=title, description=description, due_at=due_at)
        self._db.add(model)
        self._db.commit()
        return _to_domain(model)

    def get(self, todo_id: int) -> Todo | None:
        model = self._db.get(TodoModel, todo_id)
        return _to_domain(model) if model is not None else None

    def get_all(self) -> list[Todo]:
        # Ordered by due_at (nulls last) so undated items don't jumble in
        # among dated ones — the closest-due item leads the list, the same
        # "surface what needs attention first" reasoning reminders' own
        # remind_at ordering established.
        rows = (
            self._db.execute(
                select(TodoModel).order_by(TodoModel.due_at.is_(None), TodoModel.due_at)
            )
            .scalars()
            .all()
        )
        return [_to_domain(row) for row in rows]

    def update(
        self,
        todo_id: int,
        *,
        title: str | None = None,
        description: str | None = None,
        due_at: datetime | None = None,
        due_at_provided: bool = False,
        completed: bool | None = None,
    ) -> Todo | None:
        model = self._db.get(TodoModel, todo_id)
        if model is None:
            return None
        if title is not None:
            model.title = title
        if description is not None:
            model.description = description
        # due_at is the one field here where "clear it back to None" must
        # be an expressible update, unlike title/description/completed —
        # `due_at_provided` distinguishes "the field was in the request
        # body" from "it was omitted", since `due_at=None` is ambiguous
        # between the two otherwise.
        if due_at_provided:
            model.due_at = due_at
        if completed is not None:
            model.completed = completed
        self._db.commit()
        return _to_domain(model)

    def delete(self, todo_id: int) -> bool:
        model = self._db.get(TodoModel, todo_id)
        if model is None:
            return False
        self._db.delete(model)
        self._db.commit()
        return True
