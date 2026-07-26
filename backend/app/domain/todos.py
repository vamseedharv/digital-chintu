"""Domain-level concepts for todos (019_Todo) — framework-independent, no
SQLAlchemy/Pydantic coupling. See docs/architecture/03_DATABASE_DESIGN.md
and docs/features/019_Todo.md.
"""

from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True)
class Todo:
    """One to-do item. `due_at` is optional and purely informational/for
    sorting — unlike `017_Reminders`' `remind_at`, nothing schedules a
    notification against it (see docs/features/019_Todo.md's "Precondition
    check" for why that's a deliberate, explicit decision, not an
    oversight)."""

    id: int
    title: str
    description: str | None
    due_at: datetime | None
    completed: bool
    created_at: datetime
    updated_at: datetime
