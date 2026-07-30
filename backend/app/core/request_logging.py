"""Request-ID / structured request-logging middleware (043_Logging) —
closes the gap BACKLOG.md's own "004 Backend Core — remaining gaps"
tracked since Project Setup: `app/core/logging.py` configured the logger
itself, but nothing logged each request/response automatically. Builds
directly on that existing module rather than a parallel logging path —
`request_id_var` lives there precisely so every log line emitted while
handling a request (from any module, any layer) picks up the same id via
`_RequestIdFilter`, not just this middleware's own one-line-per-request
access log below.

Only wraps HTTP; Starlette's `BaseHTTPMiddleware` already passes
non-`http` scopes (the WebSocket routes `014_Conversation_UI`/
`029_Notifications` added) straight through to the app, so this needs no
special-casing for them.

`044_Monitoring` extends this middleware (rather than adding a second
one) to also feed `app/core/metrics.py`'s `MetricsCollector` — the same
per-request status code this module already logs is exactly what request-
rate/error-rate metrics need, so recording it here avoids a second pass
over every request.
"""

import logging
import time
import uuid
from collections.abc import Awaitable, Callable

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response
from starlette.types import ASGIApp

from app.core.logging import request_id_var
from app.core.metrics import MetricsCollector

logger = logging.getLogger("app.request")


class RequestLoggingMiddleware(BaseHTTPMiddleware):
    def __init__(self, app: ASGIApp, metrics_collector: MetricsCollector) -> None:
        super().__init__(app)
        self._metrics_collector = metrics_collector

    async def dispatch(
        self, request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        # A short id is enough to correlate lines within one backend.log —
        # not trusting a client-supplied X-Request-ID the way _client_key
        # (app/api/v1/endpoints/admin.py) doesn't trust client-supplied
        # X-Forwarded-For, for the same reason: a client could otherwise
        # inject an arbitrary id into another request's log trail.
        request_id = uuid.uuid4().hex[:12]
        token = request_id_var.set(request_id)
        start = time.monotonic()
        try:
            response = await call_next(request)
        except Exception:
            duration_ms = (time.monotonic() - start) * 1000
            logger.exception(
                "%s %s failed after %.1fms", request.method, request.url.path, duration_ms
            )
            # No Response object exists on this path (the exception
            # propagated past this middleware) — recorded as a synthetic
            # 500 so an unhandled exception still counts toward the error
            # rate, not just responses that made it back with a real
            # status code.
            self._metrics_collector.record(500)
            raise
        else:
            # Logged here, still inside the request_id context (not after
            # the `finally` reset below), so this access-log line itself
            # carries the same request id as everything logged while
            # handling the request.
            duration_ms = (time.monotonic() - start) * 1000
            logger.info(
                "%s %s -> %d (%.1fms)",
                request.method,
                request.url.path,
                response.status_code,
                duration_ms,
            )
            response.headers["X-Request-ID"] = request_id
            self._metrics_collector.record(response.status_code)
            return response
        finally:
            request_id_var.reset(token)
