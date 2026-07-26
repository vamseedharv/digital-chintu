"""A small built-in intent set, registered at startup purely to prove the
router end-to-end (see docs/features/015_Intent_Router.md) — real intents
belong to whichever Phase 4/5 feature actually implements that capability
(reminders, media control, etc.), registered the same way via
`IntentRouterService.register()`, not added here. `search` (034_Search)
and `add_to_shopping_list` (020_Shopping_List) are the exceptions: both
are real, shipped capabilities, not proof-of-concept placeholders, since
each feature's own scope is exactly "wire an intent for this into the
router."
"""

import re
from collections.abc import Callable
from datetime import datetime

from app.domain.intent import IntentHandler, normalize_text, phrase_matcher
from app.domain.shopping import ShoppingItem
from app.services.intent_router_service import IntentRouterService
from app.services.search_service import SearchService, SearchUnavailable

_SEARCH_TRIGGERS = ("search for", "look up", "look for", "google")

# Deliberately narrow to one phrasing shape ("add X to the/my shopping
# list") rather than trying to cover every synonym ("put X on the list",
# etc.) — the same "small, explicit, revisit once real usage reveals a
# need" discipline 015_Intent_Router's own doc applies to rule-based
# matching in general, not a broader NLU claim.
_SHOPPING_LIST_ADD_RE = re.compile(r"add\s*(.*?)\s*to\s+(?:the\s+|my\s+)?shopping list")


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


def _extract_shopping_item(text: str) -> str:
    """"add milk to the shopping list" -> "milk". Unlike
    `_extract_search_query`'s prefix-strip, the item name sits *between*
    "add" and "to ... shopping list", so this needs a real capture group,
    not a find-and-slice."""
    match = _SHOPPING_LIST_ADD_RE.search(normalize_text(text))
    return match.group(1).strip() if match else ""


def _handle_add_to_shopping_list(
    text: str, *, add_shopping_item: Callable[[str], ShoppingItem]
) -> str:
    item_name = _extract_shopping_item(text)
    if not item_name:
        return "What would you like to add to the shopping list?"

    try:
        item = add_shopping_item(item_name)
    except ValueError as exc:
        return f"I couldn't add that to the shopping list: {exc}"
    return f"Added '{item.name}' to the shopping list."


def register_builtin_intents(
    service: IntentRouterService,
    *,
    get_app_name: Callable[[], str],
    get_search_service: Callable[[], SearchService],
    add_shopping_item: Callable[[str], ShoppingItem],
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
    already built.

    `add_shopping_item` is shaped differently from both of the above:
    unlike `get_search_service`, the shopping list *does* have DB-backed
    state, so there's no live `app.state.shopping_list_service` to hand
    back — the callable itself performs the whole "open a session, add
    the item, close the session" operation and returns the created
    `ShoppingItem`, mirroring `get_app_name`'s own "resolve a fresh DB
    session per call" shape (see app/main.py's
    `_make_add_shopping_item_resolver`) rather than returning a live
    service instance whose session would already be closed by the time
    this handler tried to use it."""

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

    service.register(
        IntentHandler(
            name="add_to_shopping_list",
            matcher=lambda text: _SHOPPING_LIST_ADD_RE.search(normalize_text(text)) is not None,
            handle=lambda text: _handle_add_to_shopping_list(
                text, add_shopping_item=add_shopping_item
            ),
        )
    )
