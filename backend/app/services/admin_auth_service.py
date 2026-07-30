"""Session management for the admin panel's single-shared-credential gate
(048_Admin_Panel). In-memory only, by the same explicit design
`016_Session_Memory`'s own `SessionMemoryService` already established for
this app's other per-process state — a backend restart requiring every
admin session to re-authenticate is expected, accepted behavior, not a
gap. See docs/features/048_Admin_Panel.md's "Auth scope decision".

Session bookkeeping itself is delegated to `app/core/sessions.py`'s
`InMemorySessionStore` (037_User_Profiles) — the same mechanism
`UserAuthService` uses for real per-user accounts, so this app has one
session implementation, not two. This class's own public contract
(`available`/`login`/`logout`/`validate`) is unchanged from before that
extraction; `ADMIN_PASSWORD` remains the single, env-only credential
model 048 deliberately chose to keep separate from household user
profiles — see 037's own "Architecture decision" for why unifying the
*mechanism* without unifying the *credential model* is the right line.
"""

import hmac
from collections.abc import Callable
from datetime import UTC, datetime

from app.core.sessions import InMemorySessionStore
from app.domain.admin_auth import AdminAuthUnavailable, InvalidAdminCredentials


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
        # Payload type is `bool` (always `True`), not `None` — `get()`
        # needs to unambiguously distinguish "no such session" from "a
        # real session whose payload happens to be None", and admin auth
        # has no real payload to carry beyond "this session is valid".
        self._sessions: InMemorySessionStore[bool] = InMemorySessionStore(
            ttl_seconds=session_ttl_seconds, clock=clock
        )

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
        return self._sessions.create(True)

    def logout(self, session_id: str) -> None:
        self._sessions.destroy(session_id)

    def validate(self, session_id: str | None) -> bool:
        """`True` if `session_id` names a real, unexpired session —
        extending it (sliding expiry) as a side effect. `False` for
        `None`, an unknown id, or an expired one; never raises, so a
        caller can use this directly as an auth gate without its own
        try/except."""
        return self._sessions.get(session_id) is not None
