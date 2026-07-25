"""Domain contracts for short-term conversational memory
(016_Session_Memory).

Explicitly out of scope: surviving a process restart. This module only
describes an in-memory session's shape; persisting conversational context
beyond process lifetime (if a future feature ever needs that) is
`033_Context_Memory`'s job, not this one's — see
docs/features/016_Session_Memory.md's "Persistence decision" for the full
reasoning.
"""

from dataclasses import dataclass
from datetime import datetime

DEFAULT_SESSION_ID = "default"
"""The session used by the event-bus (voice) input path — there is exactly
one ambient conversation stream from the device's own microphone, so it
doesn't need its own caller-supplied identifier the way a REST caller
exercising multiple independent conversations might (see
app/services/session_memory_service.py)."""


@dataclass(frozen=True)
class ConversationTurn:
    """One routed utterance, recorded after the fact — never mutated once
    created."""

    utterance: str
    recognized: bool
    intent_name: str | None
    response_text: str
    occurred_at: datetime
