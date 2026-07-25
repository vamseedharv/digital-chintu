"""Application logic for intent routing: holds the registered handler set
and matches an utterance against it. See docs/features/015_Intent_Router.md.

No I/O of its own — `route()` is a plain synchronous call, safe to invoke
either from an HTTP request (app/api/v1/endpoints/intent.py) or from an
event-bus callback (app/core/intent/runtime.py). Both are first-class input
paths for this router, not one primary and one afterthought — see 015's
own doc for why.
"""

import logging

from app.domain.intent import IntentHandler, IntentRouteResult

logger = logging.getLogger(__name__)


class IntentRouterService:
    """Handler registration is the extension point Phase 4/5 features use
    to add real intents without touching this class or its callers —
    `register()` is the entire contract. Handlers are tried in
    registration order; the first match wins, so a feature registering a
    more specific phrase alongside a more general existing one should
    register before it if the two could otherwise overlap (documented
    here rather than adding a priority system nothing needs yet)."""

    def __init__(self) -> None:
        self._handlers: list[IntentHandler] = []

    def register(self, handler: IntentHandler) -> None:
        self._handlers.append(handler)

    @property
    def registered_intent_names(self) -> list[str]:
        return [handler.name for handler in self._handlers]

    def route(self, text: str) -> IntentRouteResult:
        for handler in self._handlers:
            try:
                matched = handler.matcher(text)
            except Exception:
                logger.exception("Intent matcher '%s' raised; skipping it", handler.name)
                continue
            if not matched:
                continue

            try:
                response_text = handler.handle(text)
            except Exception:
                # A handler failing (e.g. a DB read inside it) must not
                # crash the caller — same fail-soft standard as the voice
                # pipeline's event buses (one listener/handler raising
                # doesn't take down anything else).
                logger.exception(
                    "Intent handler '%s' raised while handling utterance", handler.name
                )
                return IntentRouteResult(
                    source_text=text,
                    recognized=True,
                    intent_name=handler.name,
                    response_text="Something went wrong handling that request.",
                )
            return IntentRouteResult(
                source_text=text,
                recognized=True,
                intent_name=handler.name,
                response_text=response_text,
            )

        return IntentRouteResult(
            source_text=text,
            recognized=False,
            intent_name=None,
            response_text="I didn't understand that.",
        )
