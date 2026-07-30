"""A generic, in-memory, sliding-expiry session store — the shared
mechanism behind both `048_Admin_Panel`'s `AdminAuthService` and
`037_User_Profiles`'s `UserAuthService`. Extracted here specifically so
this app has exactly one session-bookkeeping implementation, not two
parallel ones with the same shape reinvented per feature — see
`037_User_Profiles`'s own "Precondition check"/"Architecture decision"
for why: the brief's precondition explicitly asked to avoid maintaining
two auth mechanisms once a second, real one was needed.

Per-process only, same explicit design `016_Session_Memory`'s own
`SessionMemoryService` and `048`'s original `AdminAuthService`
established — a backend restart clearing every session is expected,
accepted behavior, not a gap. No background sweep task: expired entries
are purged lazily, on the next `create`/`get` call.
"""

import secrets
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta


@dataclass
class _SessionState[T]:
    payload: T
    expires_at: datetime


class InMemorySessionStore[T]:
    """Stores an arbitrary `payload` (e.g. `None` for admin's "session
    exists" concept, or a user id for `UserAuthService`) per opaque
    session id. `clock` is injectable so tests can simulate the passage
    of time without a real `sleep()`, mirroring `SessionMemoryService`'s
    own precedent."""

    def __init__(
        self,
        *,
        ttl_seconds: float,
        clock: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        self._ttl = timedelta(seconds=ttl_seconds)
        self._clock = clock
        self._sessions: dict[str, _SessionState[T]] = {}

    def create(self, payload: T) -> str:
        """Returns a new, unguessable session id
        (`secrets.token_urlsafe(32)`, 256 bits of CSPRNG entropy)."""
        self._evict_expired()
        session_id = secrets.token_urlsafe(32)
        expires_at = self._clock() + self._ttl
        self._sessions[session_id] = _SessionState(payload=payload, expires_at=expires_at)
        return session_id

    def get(self, session_id: str | None) -> T | None:
        """The session's payload if `session_id` names a real, unexpired
        session — extending it (sliding expiry) as a side effect. `None`
        for a missing id, an unknown one, or an expired one; never
        raises, so a caller can use this directly as an auth gate
        without its own try/except."""
        if session_id is None:
            return None
        self._evict_expired()
        state = self._sessions.get(session_id)
        if state is None:
            return None
        state.expires_at = self._clock() + self._ttl
        return state.payload

    def destroy(self, session_id: str) -> None:
        self._sessions.pop(session_id, None)

    def _evict_expired(self) -> None:
        now = self._clock()
        expired = [
            session_id for session_id, state in self._sessions.items() if state.expires_at <= now
        ]
        for session_id in expired:
            del self._sessions[session_id]
