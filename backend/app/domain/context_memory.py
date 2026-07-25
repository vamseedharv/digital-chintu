"""Domain-level concepts for durable, cross-session context memory
(033_Context_Memory) — framework-independent, no SQLAlchemy/Pydantic
coupling. See docs/architecture/03_DATABASE_DESIGN.md and
docs/features/033_Context_Memory.md.

Distinct from 016_Session_Memory's `ConversationTurn`: a `ContextFact` is a
named, caller-chosen learned value (e.g. "favorite_team" -> "Warriors")
meant to persist across restarts and across conversations, not a
transcript of what was said. There is no fixed set of keys the way
`SettingKey` enumerates every managed setting (app/domain/settings.py) —
any feature can record a new fact under a new key without a code change
here, the same "generic key/value, no migration per new key" shape
Settings already established (app/db/models.py's `SettingModel`)."""

from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True)
class ContextFact:
    """One durable, named fact. `source` is an optional free-text tag
    identifying which subsystem recorded it (e.g. "intent:favorite_team")
    — purely for provenance/auditing (see docs/architecture/06_SECURITY.md's
    Context Memory decision), never interpreted by this feature itself."""

    key: str
    value: str
    source: str | None
    created_at: datetime
    updated_at: datetime
