"""Domain-level concepts for the shopping list (020_Shopping_List) —
framework-independent, no SQLAlchemy/Pydantic coupling. See
docs/architecture/03_DATABASE_DESIGN.md and
docs/features/020_Shopping_List.md.

Deliberately its own dataclass/table, not a shared "list item" model with
019_Todo — see docs/features/020_Shopping_List.md's "Precondition check"
for why: the two features reuse the same repository/service/API
*pattern*, the same way 018_Alarms reused 017_Reminders' NotificationSink
*interface* without merging their tables, but a shopping item's natural
shape (a name + an optional quantity, no due date) differs enough from a
to-do item's (a title + an optional due date, no quantity) that forcing
both into one schema would mean columns that are meaningful for one type
and dead weight for the other.
"""

from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True)
class ShoppingItem:
    """One shopping list item. `quantity` is a free-text field (e.g. "2
    gallons", "1 dozen") rather than a structured amount+unit — a
    structured unit system is exactly the kind of not-yet-needed
    complexity "do not implement future features" rules out."""

    id: int
    name: str
    quantity: str | None
    completed: bool
    created_at: datetime
    updated_at: datetime
