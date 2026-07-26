"""Domain-level concepts for free-text notes (021_Notes) — framework-
independent, no SQLAlchemy/Pydantic coupling. See
docs/architecture/03_DATABASE_DESIGN.md and docs/features/021_Notes.md.
"""

from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True)
class Note:
    """One free-text note. `title` is optional — a quick note doesn't
    need one, and the list view falls back to a body preview when it's
    absent (see NoteRepository.get_all's caller-facing use). `body` is
    the one required field: a note with no content isn't a note."""

    id: int
    title: str | None
    body: str
    created_at: datetime
    updated_at: datetime
