"""A small built-in intent set, registered at startup purely to prove the
router end-to-end (see docs/features/015_Intent_Router.md) — real intents
belong to whichever Phase 4/5 feature actually implements that capability
(reminders, media control, etc.), registered the same way via
`IntentRouterService.register()`, not added here.
"""

from collections.abc import Callable
from datetime import datetime

from app.domain.intent import IntentHandler, phrase_matcher
from app.services.intent_router_service import IntentRouterService


def _format_time(now: datetime) -> str:
    return now.strftime("%I:%M %p").lstrip("0")


def register_builtin_intents(
    service: IntentRouterService, *, get_app_name: Callable[[], str]
) -> None:
    """`get_app_name` is a callable, not a plain string, because the
    assistant's name is a DB-overridable Setting (008_Settings) that can
    change at runtime — resolved fresh on every "who are you" utterance,
    not baked in at registration time. See app/main.py for what it's
    wired to (a fresh, short-lived DB session per call, since routing can
    happen outside any HTTP request — e.g. triggered by a wake event)."""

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
