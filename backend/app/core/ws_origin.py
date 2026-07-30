"""WebSocket handshake origin validation (040_Web_App).

`CORSMiddleware` does not govern the WebSocket upgrade handshake at
all — a page from an untrusted origin can open a WebSocket to this
backend and receive whatever it pushes (live conversation transcripts,
`014_Conversation_UI`; live notifications, `029_Notifications`)
regardless of `CORS_ORIGINS`, unless a route checks the `Origin` header
itself. This reuses the same allow-list `CORSMiddleware` already
enforces for every REST route, rather than a second, separate origin
policy.
"""


def is_allowed_ws_origin(origin: str | None, allowed_origins: list[str]) -> bool:
    """`True` if `origin` is in `allowed_origins`, or if there's no
    `Origin` header at all.

    A missing `Origin` is deliberately allowed: only a *browser* attaches
    `Origin` (that's the same-origin policy this check exists to
    enforce) — a non-browser client (a native mobile app, a CLI tool, a
    test harness) was never subject to that policy in the first place,
    so rejecting a missing header would only break legitimate non-browser
    clients without stopping anything a determined attacker couldn't
    already do by omitting or forging the header themselves. The actual
    threat this defends against is a victim's own browser, on an
    attacker's page, silently connecting using the victim's session —
    that browser always sends a real `Origin` reflecting the attacker's
    page, which is exactly what gets rejected here.
    """
    if origin is None:
        return True
    return origin in allowed_origins
