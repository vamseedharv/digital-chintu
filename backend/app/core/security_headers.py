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
"Non-goals" for the full reasoning. This is also why `051_Browser_Wake_Word`
deliberately forces `onnxruntime-web` into single-threaded WASM mode
instead of adding `Cross-Origin-Opener-Policy`/`Cross-Origin-Embedder-Policy`
— COEP's `require-corp` would block the YouTube iframe unless it sent back
a matching `Cross-Origin-Resource-Policy` header, which this app doesn't
control — same class of risk as a strict CSP, avoided the same way.
"""

from collections.abc import Awaitable, Callable

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response

_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "strict-origin-when-cross-origin",
    # Geolocation/camera are still never needed. Microphone access *is*
    # now needed, but only for viewers who opt into browser-side wake-word
    # detection (`051_Browser_Wake_Word`, `browser_wake_word_enabled`,
    # default off) — `(self)` scopes it to this app's own origin only,
    # never a wildcard or a delegated third party. The voice pipeline's
    # *server-side* microphone access (`011_Wake_Word`) is unrelated and
    # was never a browser permission in the first place — this header only
    # ever governed browser mic access, which is genuinely used now.
    "Permissions-Policy": "geolocation=(), microphone=(self), camera=()",
}


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    async def dispatch(
        self, request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        response = await call_next(request)
        for name, value in _HEADERS.items():
            response.headers.setdefault(name, value)
        return response
