"""Baseline security response headers (040_Web_App) — the general
"harden for a client reachable beyond a trusted LAN" pass
docs/architecture/06_SECURITY.md's own "Not implemented yet" list left
open. Applied to every response, REST and error alike.

Deliberately does **not** set `Strict-Transport-Security`: this app
doesn't know whether it's being served directly over plain HTTP (the
default LAN/dev deployment) or behind a TLS-terminating reverse proxy —
asserting HSTS unconditionally would be actively wrong for the former
(a browser that's told "always use HTTPS for this host" against a host
that only ever serves HTTP breaks outright). Add HSTS at whatever
reverse proxy terminates TLS in a real deployment — see
docs/architecture/07_DEPLOYMENT.md.

Also deliberately does **not** set a `Content-Security-Policy`: this
backend serves both a browser dashboard (with an embedded YouTube
iframe, `026_YouTube`) and a Spotify OAuth redirect flow
(`025_Spotify`) whose exact required directives depend on
per-deployment configuration (`VITE_API_BASE_URL`, the Spotify redirect
URI) — getting a CSP wrong here risks silently breaking those features
rather than hardening anything. See docs/features/040_Web_App.md's own
"Non-goals" for the full reasoning.
"""

from collections.abc import Awaitable, Callable

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response

_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "strict-origin-when-cross-origin",
    # No API/UI in this app ever needs browser geolocation/microphone/
    # camera access — the voice pipeline's own microphone access is the
    # server/device's own audio input (`011_Wake_Word`), never the
    # browser's, so disabling these is a correctness statement, not just
    # a precaution.
    "Permissions-Policy": "geolocation=(), microphone=(), camera=()",
}


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    async def dispatch(
        self, request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        response = await call_next(request)
        for name, value in _HEADERS.items():
            response.headers.setdefault(name, value)
        return response
