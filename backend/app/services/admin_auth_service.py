"""Session management for the admin panel's single-shared-credential gate
(048_Admin_Panel). In-memory only, by the same explicit design
`016_Session_Memory`'s own `SessionMemoryService` already established for
this app's other per-process state — a backend restart requiring every
admin session to re-authenticate is expected, accepted behavior, not a
gap. See docs/features/048_Admin_Panel.md's "Auth scope decision".

No background sweep task: expired sessions are purged lazily, on the
next `login`/`validate` call — same "don't introduce a scheduled job a
feature doesn't yet need to prove itself" stance `SessionMemoryService`
already documents for its own eviction.
"""

import hmac
import secrets
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from app.domain.admin_auth import AdminAuthUnavailable, InvalidAdminCredentials


@dataclass
class _SessionState:
    expires_at: datetime


class AdminAuthService:
    """`admin_password` is `None` when `ADMIN_PASSWORD` is unset —
    `available` reports that, and every method needing a password raises
    `AdminAuthUnavailable` rather than ever comparing against a missing
    value. Session expiry is a sliding window: each successful
    `validate()` call extends it, so an actively-used admin session
    doesn't expire mid-task while an abandoned one still times out.
    `clock` is injectable so tests can simulate the passage of time
    without a real `sleep()`, mirroring `SessionMemoryService`'s own
    precedent."""

    def __init__(
        self,
        admin_password: str | None,
        *,
        session_ttl_seconds: float,
        clock: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        self._admin_password = admin_password
        self._ttl = timedelta(seconds=session_ttl_seconds)
        self._clock = clock
        self._sessions: dict[str, _SessionState] = {}

    @property
    def available(self) -> bool:
        return self._admin_password is not None

    def login(self, password: str) -> str:
        """Returns a new session id on success. Raises
        `AdminAuthUnavailable` if no admin password is configured,
        `InvalidAdminCredentials` if `password` doesn't match."""
        if self._admin_password is None:
            raise AdminAuthUnavailable("Admin panel isn't configured — set ADMIN_PASSWORD.")
        # Constant-time comparison — a naive `==` would leak the number
        # of matching leading characters through response timing,
        # letting an attacker recover the password one character at a
        # time.
        if not hmac.compare_digest(password, self._admin_password):
            raise InvalidAdminCredentials("Incorrect password")
        self._evict_expired()
        session_id = secrets.token_urlsafe(32)
        self._sessions[session_id] = _SessionState(expires_at=self._clock() + self._ttl)
        return session_id

    def logout(self, session_id: str) -> None:
        self._sessions.pop(session_id, None)

    def validate(self, session_id: str | None) -> bool:
        """`True` if `session_id` names a real, unexpired session —
        extending it (sliding expiry) as a side effect. `False` for
        `None`, an unknown id, or an expired one; never raises, so a
        caller can use this directly as an auth gate without its own
        try/except."""
        if session_id is None:
            return False
        self._evict_expired()
        state = self._sessions.get(session_id)
        if state is None:
            return False
        state.expires_at = self._clock() + self._ttl
        return True

    def _evict_expired(self) -> None:
        now = self._clock()
        expired = [
            session_id for session_id, state in self._sessions.items() if state.expires_at <= now
        ]
        for session_id in expired:
            del self._sessions[session_id]
