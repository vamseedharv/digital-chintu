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
from app.domain.session_memory import DEFAULT_SESSION_ID
from app.services.session_memory_service import SessionMemoryService

logger = logging.getLogger(__name__)


class IntentRouterService:
    """Handler registration is the extension point Phase 4/5 features use
    to add real intents without touching this class or its callers —
    `register()` is the entire contract. Handlers are tried in
    registration order; the first match wins, so a feature registering a
    more specific phrase alongside a more general existing one should
    register before it if the two could otherwise overlap (documented
    here rather than adding a priority system nothing needs yet).

    `session_memory`, if supplied, is recorded into after every `route()`
    call, matched or not (016_Session_Memory) — a `session_id` keyword lets
    a caller thread multiple independent conversations through the same
    router; the event-bus input path never passes one, since there's only
    one ambient voice-conversation stream (see
    `app/domain/session_memory.py`'s `DEFAULT_SESSION_ID`). This router
    doesn't yet *read* session memory back to influence matching — the
    recording is groundwork for a future handler that wants conversational
    context, not a behavior change of its own (see 016's Non-goals)."""

    def __init__(self, *, session_memory: SessionMemoryService | None = None) -> None:
        self._handlers: list[IntentHandler] = []
        self._session_memory = session_memory

    def register(self, handler: IntentHandler) -> None:
        self._handlers.append(handler)

    @property
    def registered_intent_names(self) -> list[str]:
        return [handler.name for handler in self._handlers]

    def route(self, text: str, *, session_id: str = DEFAULT_SESSION_ID) -> IntentRouteResult:
        result = self._match(text)
        if self._session_memory is not None:
            self._session_memory.record_turn(
                session_id,
                utterance=result.source_text,
                recognized=result.recognized,
                intent_name=result.intent_name,
                response_text=result.response_text,
            )
        return result

    def _match(self, text: str) -> IntentRouteResult:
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
