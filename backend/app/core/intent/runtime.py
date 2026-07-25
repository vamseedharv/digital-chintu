"""Bridges the STT -> intent-routing handoff: subscribes to the existing
`transcription_events` bus (no changes to app/core/voice/stt_events.py or
stt_runtime.py — that interface is treated as stable, the same precondition
`012_Speech_To_Text` established for its own relationship to `011`), routes
each transcribed utterance through an `IntentRouterService`, and publishes
the result on `intent_events` for whatever consumes it next. Nothing does
yet — `014_Conversation_UI`'s echo-via-TTS behavior is unaffected by this
feature; see docs/features/015_Intent_Router.md for why wiring a real reply
into that UI is deliberately left for later, not done here."""

import logging
from datetime import UTC, datetime

from app.core.intent.events import IntentEventBus, IntentRoutedEvent, intent_events
from app.core.voice.stt_events import (
    TranscriptionEvent,
    TranscriptionEventBus,
    transcription_events,
)
from app.services.intent_router_service import IntentRouterService

logger = logging.getLogger(__name__)


class IntentRouterRuntime:
    """`service` holds the actual matching/registration logic
    (app/services/intent_router_service.py) — this class only owns the
    event-bus subscription lifecycle, mirroring `SttRuntime`/`TtsRuntime`'s
    own `start()`/`stop()` shape. No `enabled` toggle: unlike the ML-backed
    voice runtimes, rule-based routing has no meaningful resource cost to
    gate, so there's nothing for a Settings toggle to trade off."""

    def __init__(
        self,
        *,
        service: IntentRouterService,
        transcription_bus: TranscriptionEventBus = transcription_events,
        intent_bus: IntentEventBus = intent_events,
    ) -> None:
        self._service = service
        self._transcription_bus = transcription_bus
        self._intent_bus = intent_bus
        self._started = False

    @property
    def started(self) -> bool:
        return self._started

    async def start(self) -> None:
        if self._started:
            return
        self._transcription_bus.subscribe(self._on_transcription)
        self._started = True

    async def stop(self) -> None:
        if self._started:
            self._transcription_bus.unsubscribe(self._on_transcription)
            self._started = False

    async def _on_transcription(self, event: TranscriptionEvent) -> None:
        result = self._service.route(event.text)
        await self._intent_bus.publish(
            IntentRoutedEvent(
                source_text=result.source_text,
                recognized=result.recognized,
                intent_name=result.intent_name,
                response_text=result.response_text,
                routed_at=datetime.now(UTC),
                transcription_event=event,
            )
        )
