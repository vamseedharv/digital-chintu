"""Login-attempt rate limiting (040_Web_App) — closes the gap
docs/architecture/06_SECURITY.md's own "What this does not cover" flagged
for `048_Admin_Panel`: "No rate limiting on login attempts, no account
lockout." Deliberately targets that one concretely brute-forceable
surface, not a blanket limiter across every `/api/v1` endpoint — see
docs/features/040_Web_App.md's "Scope decision" for why a general-purpose
limiter risked breaking legitimate polling traffic (and, in this repo's
own test suite, hundreds of rapid requests sharing one synthetic client
identity) for no corresponding security benefit, when the actual
documented gap is one specific, guessable-secret endpoint.
"""

from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta


@dataclass
class _Window:
    started_at: datetime
    count: int = 0


class RateLimiter:
    """Fixed-window limiter: at most `max_requests` per `window_seconds`
    per key. Deliberately in-memory/per-process — same "no external
    dependency, no scheduled sweep, a restart clears state" tier
    `AdminAuthService`'s own session store already established for this
    app's other per-process state; a distributed limiter would need a
    shared store this app's single-household, single-process deployment
    model doesn't need. `clock` is injectable so tests can simulate the
    passage of time without a real `sleep()`, mirroring
    `AdminAuthService`'s own precedent.
    """

    def __init__(
        self,
        *,
        max_requests: int,
        window_seconds: float,
        clock: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        self._max_requests = max_requests
        self._window = timedelta(seconds=window_seconds)
        self._clock = clock
        self._windows: dict[str, _Window] = {}

    def allow(self, key: str) -> bool:
        """Records one attempt for `key` and returns whether it's within
        the limit for the current window. Always records, even when
        rejecting, so a caller who keeps hammering doesn't get a fresh
        window by retrying mid-window."""
        now = self._clock()
        window = self._windows.get(key)
        if window is None or now - window.started_at >= self._window:
            window = _Window(started_at=now)
            self._windows[key] = window
        window.count += 1
        return window.count <= self._max_requests

    def reset(self, key: str) -> None:
        """Clears `key`'s window — call this after a *successful* login
        so a legitimate user who mistyped a few times isn't still
        throttled after finally getting it right."""
        self._windows.pop(key, None)
