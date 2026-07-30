"""In-process request metrics collection (044_Monitoring) — fed by
`app/core/request_logging.py`'s `RequestLoggingMiddleware` on every
request, read by `GET /api/v1/admin/metrics` for the Admin Panel
dashboard. Process-lifetime/in-memory only, the same posture already
established by `app/core/sessions.py`'s `InMemorySessionStore` and
`app/core/rate_limit.py`'s `RateLimiter` — no new persistence mechanism
for data that's only ever meaningful about the currently-running
process.
"""

import time
from collections import deque
from collections.abc import Callable
from dataclasses import dataclass

# The rolling window "recent" rates are computed over. Not user/env
# configurable — an internal implementation detail of what "recent" means
# for this dashboard, not a deployment knob like 043_Logging's rotation
# policy.
_WINDOW_SECONDS = 60.0
# Bounds memory regardless of a traffic burst — the same "bounded
# regardless of volume" reasoning 043_Logging's own rotation policy
# already established for Pi-class hardware.
_MAX_WINDOW_ENTRIES = 2000


@dataclass(frozen=True)
class MetricsSnapshot:
    uptime_seconds: float
    requests_total: int
    requests_by_status_class: dict[str, int]
    errors_total: int
    error_rate: float
    requests_per_minute: float
    errors_per_minute: float
    window_seconds: float


class MetricsCollector:
    def __init__(self, clock: Callable[[], float] = time.monotonic) -> None:
        self._clock = clock
        self._start_time = clock()
        self._requests_total = 0
        self._by_status_class: dict[str, int] = {}
        # (timestamp, status_code) — only the recent window needs the
        # per-request detail; lifetime totals are tracked as plain counters
        # above instead of by scanning this deque, so it can be trimmed
        # freely without losing history that matters.
        self._recent: deque[tuple[float, int]] = deque(maxlen=_MAX_WINDOW_ENTRIES)

    def record(self, status_code: int) -> None:
        now = self._clock()
        self._requests_total += 1
        status_class = f"{status_code // 100}xx"
        self._by_status_class[status_class] = self._by_status_class.get(status_class, 0) + 1
        self._recent.append((now, status_code))

    def snapshot(self) -> MetricsSnapshot:
        now = self._clock()
        cutoff = now - _WINDOW_SECONDS
        while self._recent and self._recent[0][0] < cutoff:
            self._recent.popleft()

        recent_total = len(self._recent)
        recent_errors = sum(1 for _, code in self._recent if code >= 500)
        rate_scale = 60.0 / _WINDOW_SECONDS

        errors_total = self._by_status_class.get("5xx", 0)
        error_rate = (errors_total / self._requests_total) if self._requests_total else 0.0

        return MetricsSnapshot(
            uptime_seconds=now - self._start_time,
            requests_total=self._requests_total,
            requests_by_status_class=dict(self._by_status_class),
            errors_total=errors_total,
            error_rate=error_rate,
            requests_per_minute=recent_total * rate_scale,
            errors_per_minute=recent_errors * rate_scale,
            window_seconds=_WINDOW_SECONDS,
        )
