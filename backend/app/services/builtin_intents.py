"""A small built-in intent set, registered at startup purely to prove the
router end-to-end (see docs/features/015_Intent_Router.md) — real intents
belong to whichever Phase 4/5 feature actually implements that capability
(reminders, media control, etc.), registered the same way via
`IntentRouterService.register()`, not added here. `search` (034_Search)
is the one exception: it's a real, shipped capability, not a
proof-of-concept placeholder, since 034's own scope is exactly "wire a
search intent into the router."
"""

from collections.abc import Callable
from datetime import datetime

from app.domain.intent import IntentHandler, normalize_text, phrase_matcher
from app.services.intent_router_service import IntentRouterService
from app.services.search_service import SearchService, SearchUnavailable

_SEARCH_TRIGGERS = ("search for", "look up", "look for", "google")


def _format_time(now: datetime) -> str:
    return now.strftime("%I:%M %p").lstrip("0")


def _extract_search_query(text: str) -> str:
    """Strips whichever trigger phrase matched off the front of the
    utterance, returning whatever's left as the actual query — e.g.
    "search for python asyncio" -> "python asyncio". Deliberately doesn't
    include a bare "search" trigger (only "search for") — "research"
    contains "search" as a substring, which would otherwise false-match
    any utterance mentioning research."""
    normalized = normalize_text(text)
    for trigger in _SEARCH_TRIGGERS:
        index = normalized.find(trigger)
        if index != -1:
            remainder = normalized[index + len(trigger) :].strip()
            if remainder:
                return remainder
    return ""


def _handle_search(text: str, *, get_search_service: Callable[[], SearchService]) -> str:
    query = _extract_search_query(text)
    if not query:
        return "What would you like me to search for?"

    search_service = get_search_service()
    try:
        results = search_service.search(query)
    except SearchUnavailable as exc:
        return str(exc)

    if not results:
        return f"I couldn't find anything for '{query}'."
    top = results[0]
    return f"Top result for '{query}': {top.title} — {top.snippet}"


def register_builtin_intents(
    service: IntentRouterService,
    *,
    get_app_name: Callable[[], str],
    get_search_service: Callable[[], SearchService],
) -> None:
    """`get_app_name` is a callable, not a plain string, because the
    assistant's name is a DB-overridable Setting (008_Settings) that can
    change at runtime — resolved fresh on every "who are you" utterance,
    not baked in at registration time. See app/main.py for what it's
    wired to (a fresh, short-lived DB session per call, since routing can
    happen outside any HTTP request — e.g. triggered by a wake event).

    `get_search_service` is the same "resolve fresh, don't cache at
    registration" pattern applied to `034_Search`'s `SearchService` — it
    has no DB-backed state of its own to go stale, but resolving it via
    `app.state` at call time (see app/main.py's
    `_make_search_service_resolver`) rather than capturing a direct
    reference keeps this handler consistent with `who_are_you`'s own
    resolver, and lets tests swap in a fake provider after the app is
    already built."""

    service.register(
        IntentHandler(
            name="greeting",
            matcher=phrase_matcher("hello", "hi there", "hey there"),
            handle=lambda _text: "Hello! How can I help you?",
        )
    )

    service.register(
        IntentHandler(
            name="what_time_is_it",
            matcher=phrase_matcher("what time is it", "what's the time", "current time"),
            handle=lambda _text: f"It's {_format_time(datetime.now())}.",
        )
    )

    service.register(
        IntentHandler(
            name="who_are_you",
            matcher=phrase_matcher(
                "who are you", "what is your name", "what's your name", "what are you"
            ),
            handle=lambda _text: f"I'm {get_app_name()}, your assistant.",
        )
    )

    service.register(
        IntentHandler(
            name="search",
            matcher=phrase_matcher(*_SEARCH_TRIGGERS),
            handle=lambda text: _handle_search(text, get_search_service=get_search_service),
        )
    )
