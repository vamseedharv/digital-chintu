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
"""

import logging
import time
import uuid
from collections.abc import Awaitable, Callable

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response

from app.core.logging import request_id_var

logger = logging.getLogger("app.request")


class RequestLoggingMiddleware(BaseHTTPMiddleware):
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
            return response
        finally:
            request_id_var.reset(token)
