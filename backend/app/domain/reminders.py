"""Domain-level concepts for reminders (017_Reminders) — framework-
independent, no SQLAlchemy/Pydantic coupling. See
docs/architecture/03_DATABASE_DESIGN.md and docs/features/017_Reminders.md.
"""

from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True)
class Reminder:
    """One reminder. `completed` is a user action (marked done, whether or
    not it has fired yet); `fired_at` is a system action (the scheduler
    already sent the notification) — the two are independent, see
    docs/features/017_Reminders.md's "Delivery semantics"."""

    id: int
    title: str
    description: str | None
    remind_at: datetime
    completed: bool
    fired_at: datetime | None
    created_at: datetime
    updated_at: datetime
