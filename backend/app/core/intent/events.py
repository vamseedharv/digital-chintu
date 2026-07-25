"""The intent-routing output contract. A future feature (e.g. whatever in
Phase 4/5 first wants to act on a routed intent, or a later revision of
014_Conversation_UI's own reply) subscribes to `intent_events` at its own
startup and never needs to touch this module or app/core/intent/runtime.py
— same shape as app/core/voice/stt_events.py's own handoff contract (see
docs/features/015_Intent_Router.md)."""

import logging
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import datetime

from app.core.voice.stt_events import TranscriptionEvent

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class IntentRoutedEvent:
    """The result of routing one transcribed utterance.
    `transcription_event` is the `TranscriptionEvent` that triggered this
    routing — carries the original text, confidence, and the wake event
    behind it, so a consumer doesn't need a second correlation mechanism.
    `intent_name` is `None` when nothing matched (`recognized=False`)."""

    source_text: str
    recognized: bool
    intent_name: str | None
    response_text: str
    routed_at: datetime
    transcription_event: TranscriptionEvent


IntentRoutedListener = Callable[[IntentRoutedEvent], Awaitable[None]]


class IntentEventBus:
    """A minimal in-process pub/sub, identical in shape to
    app/core/voice/stt_events.py's TranscriptionEventBus — one listener
    raising doesn't stop the others from receiving the event."""

    def __init__(self) -> None:
        self._listeners: list[IntentRoutedListener] = []

    def subscribe(self, listener: IntentRoutedListener) -> None:
        self._listeners.append(listener)

    def unsubscribe(self, listener: IntentRoutedListener) -> None:
        self._listeners.remove(listener)

    async def publish(self, event: IntentRoutedEvent) -> None:
        for listener in list(self._listeners):
            try:
                await listener(event)
            except Exception:
                logger.exception("Intent-routed event listener %r failed", listener)


intent_events = IntentEventBus()
