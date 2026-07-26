"""Data access for the notes table — plain reads/writes/deletes, no
business rules (validation lives in app/services/note_service.py,
mirroring todo_repository.py's/reminder_repository.py's own split).

Same SQLite naive-round-trip wrinkle as every other `DateTime` column in
this app (see reminder_repository.py's module docstring for the full
explanation) — `_ensure_utc` re-attaches UTC tzinfo on every read.
"""

from datetime import UTC, datetime

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.db.models import NoteModel
from app.domain.notes import Note


def _ensure_utc(value: datetime) -> datetime:
    return value if value.tzinfo is not None else value.replace(tzinfo=UTC)


def _to_domain(model: NoteModel) -> Note:
    return Note(
        id=model.id,
        title=model.title,
        body=model.body,
        created_at=_ensure_utc(model.created_at),
        updated_at=_ensure_utc(model.updated_at),
    )


class NoteRepository:
    def __init__(self, db: Session) -> None:
        self._db = db

    def create(self, *, title: str | None, body: str) -> Note:
        model = NoteModel(title=title, body=body)
        self._db.add(model)
        self._db.commit()
        return _to_domain(model)

    def get(self, note_id: int) -> Note | None:
        model = self._db.get(NoteModel, note_id)
        return _to_domain(model) if model is not None else None

    def get_all(self, *, query: str | None = None) -> list[Note]:
        """Most-recently-updated first — the natural "what did I just
        write" ordering for a notes list, distinct from `todos`'
        due_at/`shopping_items`' completed-then-id ordering, since a note
        has neither a due date nor a checked state.

        `query`, if given, filters to notes whose `title` or `body`
        contains it (case-insensitive substring match via SQL `LIKE`) —
        this *is* "in-app search" for this feature: a plain filter
        against the existing columns, no separate search index or
        schema change needed (see docs/features/021_Notes.md's
        "Precondition check"). A full table scan, the same "small table"
        reasoning every other table here already accepts.
        """
        statement = select(NoteModel)
        if query:
            pattern = f"%{query}%"
            statement = statement.where(
                or_(NoteModel.title.ilike(pattern), NoteModel.body.ilike(pattern))
            )
        statement = statement.order_by(NoteModel.updated_at.desc())
        rows = self._db.execute(statement).scalars().all()
        return [_to_domain(row) for row in rows]

    def update(
        self,
        note_id: int,
        *,
        title: str | None = None,
        title_provided: bool = False,
        body: str | None = None,
    ) -> Note | None:
        model = self._db.get(NoteModel, note_id)
        if model is None:
            return None
        # title is clearable ("remove the title, keep the body") — the
        # same `X_provided` distinction todo_repository.py's due_at and
        # shopping_item_repository.py's quantity already use, for the
        # same reason: `title=None` is ambiguous between "clear it" and
        # "field omitted" without a separate flag.
        if title_provided:
            model.title = title
        if body is not None:
            model.body = body
        self._db.commit()
        return _to_domain(model)

    def delete(self, note_id: int) -> bool:
        model = self._db.get(NoteModel, note_id)
        if model is None:
            return False
        self._db.delete(model)
        self._db.commit()
        return True
