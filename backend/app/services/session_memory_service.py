"""Short-term, per-process conversational memory (016_Session_Memory):
recent turns and the most recently matched intent per session, so a future
handler can consult "what did we just talk about" without the caller
re-supplying that context every request. In-memory only, by explicit
design — see docs/features/016_Session_Memory.md's "Persistence decision".

No background sweep task: expired sessions are purged lazily, on the next
`record_turn`/`get_recent_turns`/`get_active_intent` call, matching this
project's stance against introducing infrastructure (a scheduled job) a
feature doesn't yet need to prove itself. If tracked-session churn ever
grows large enough between calls to matter, a scheduled sweep is the
obvious next step — but that would be `core/scheduler.py`'s first real
job, a separate decision, not one to make silently here.
"""

from collections import deque
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from app.domain.session_memory import ConversationTurn


@dataclass
class _SessionState:
    turns: deque[ConversationTurn]
    last_active_at: datetime
    active_intent: str | None = None


class SessionMemoryService:
    """`max_turns` bounds each session's own history (a `deque(maxlen=...)`
    silently drops the oldest turn once full — "recent turns", not a full
    transcript). `ttl_seconds` is inactivity-based: a session with no new
    turn for that long is treated as over and evicted on the next access,
    not proactively. `clock` is injectable so tests can simulate the
    passage of time without a real `sleep()`."""

    def __init__(
        self,
        *,
        max_turns: int = 10,
        ttl_seconds: float = 300.0,
        clock: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        self._max_turns = max_turns
        self._ttl = timedelta(seconds=ttl_seconds)
        self._clock = clock
        self._sessions: dict[str, _SessionState] = {}

    def record_turn(
        self,
        session_id: str,
        *,
        utterance: str,
        recognized: bool,
        intent_name: str | None,
        response_text: str,
    ) -> None:
        self._evict_expired()
        now = self._clock()
        state = self._sessions.get(session_id)
        if state is None:
            state = _SessionState(turns=deque(maxlen=self._max_turns), last_active_at=now)
            self._sessions[session_id] = state
        state.turns.append(
            ConversationTurn(
                utterance=utterance,
                recognized=recognized,
                intent_name=intent_name,
                response_text=response_text,
                occurred_at=now,
            )
        )
        state.last_active_at = now
        # A turn that didn't match anything never clears a previously
        # active intent — an unmatched follow-up doesn't necessarily mean
        # the active topic changed. Only a *new* recognized match
        # overwrites it.
        if recognized:
            state.active_intent = intent_name

    def get_recent_turns(self, session_id: str) -> list[ConversationTurn]:
        self._evict_expired()
        state = self._sessions.get(session_id)
        return list(state.turns) if state is not None else []

    def get_active_intent(self, session_id: str) -> str | None:
        self._evict_expired()
        state = self._sessions.get(session_id)
        return state.active_intent if state is not None else None

    def clear_session(self, session_id: str) -> None:
        self._sessions.pop(session_id, None)

    def _evict_expired(self) -> None:
        now = self._clock()
        expired = [
            session_id
            for session_id, state in self._sessions.items()
            if now - state.last_active_at > self._ttl
        ]
        for session_id in expired:
            del self._sessions[session_id]
