"""Bridges the existing wake-word/STT event buses to WebSocket-connected
conversation clients. This is the visible front-end's backend half —
`014_Conversation_UI` — and deliberately makes **no changes** to
`app/core/voice/{runtime,events,stt_runtime,stt_events,tts_runtime}.py`:
same "consumer of the existing design" precedent `012`/`013` already set
(see their own module docstrings). TTS stays request-driven and is called
directly by the frontend (`POST /api/v1/tts/speak`), not from here — this
module only ever *reads* wake-word/STT events, it never triggers speech.

Connection management (connect/disconnect/broadcast-with-silent-drop, plus
a heartbeat) is `052_Cloud_Voice_Endpoints`' shared `ConnectionRegistry`
(`app/core/ws_registry.py`, extracted in `052c`) — this module no longer
defines its own `ConnectionLike`/`set` of connections. Nothing about this
class's own public surface (`connect`/`disconnect`/`start`/`stop`) changed
for its callers; the registry is purely an internal implementation detail."""

import logging
from dataclasses import dataclass

from app.core.voice.events import WakeWordEvent, WakeWordEventBus, wake_word_events
from app.core.voice.stt_events import (
    TranscriptionEvent,
    TranscriptionEventBus,
    transcription_events,
)
from app.core.ws_registry import ConnectionLike, ConnectionRegistry

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class ListeningStartedMessage:
    trigger: str
    detected_at: str

    def to_dict(self) -> dict[str, object]:
        return {
            "type": "listening_started",
            "trigger": self.trigger,
            "detected_at": self.detected_at,
        }


@dataclass(frozen=True)
class TranscriptMessage:
    text: str
    confidence: float | None
    transcribed_at: str
    trigger: str

    def to_dict(self) -> dict[str, object]:
        return {
            "type": "transcript",
            "text": self.text,
            "confidence": self.confidence,
            "transcribed_at": self.transcribed_at,
            "trigger": self.trigger,
        }


class ConversationRuntime:
    """Fans out wake-word/transcription events to every currently-connected
    conversation WebSocket. One listener per bus, subscribed once in
    `start()` (mirrors `WakeWordRuntime`/`SttRuntime`/`TtsRuntime`'s own
    `start()`/`stop()` lifecycle, run from `main.py`'s `lifespan()`) rather
    than per-connection — connections come and go far more often than the
    process itself starts/stops, so there's no reason to pay a
    subscribe/unsubscribe cost per WebSocket.

    A listener raising, or one connection's `send_json` failing, never
    affects any other connection or bus subscriber — same fail-soft
    isolation `WakeWordEventBus`/`TranscriptionEventBus` already apply to
    their own listeners."""

    def __init__(
        self,
        *,
        wake_bus: WakeWordEventBus = wake_word_events,
        transcription_bus: TranscriptionEventBus = transcription_events,
        heartbeat_interval_seconds: float | None = 30.0,
    ) -> None:
        self._wake_bus = wake_bus
        self._transcription_bus = transcription_bus
        self._registry: ConnectionRegistry[ConnectionLike] = ConnectionRegistry(
            name="Conversation", heartbeat_interval_seconds=heartbeat_interval_seconds
        )
        self._started = False

    async def start(self) -> None:
        if self._started:
            return
        self._wake_bus.subscribe(self._on_wake)
        self._transcription_bus.subscribe(self._on_transcription)
        self._registry.start_heartbeat()
        self._started = True

    async def stop(self) -> None:
        if self._started:
            self._wake_bus.unsubscribe(self._on_wake)
            self._transcription_bus.unsubscribe(self._on_transcription)
            await self._registry.stop_heartbeat()
            self._started = False
        self._registry.clear()

    def connect(self, connection: ConnectionLike) -> None:
        self._registry.connect(connection)

    def disconnect(self, connection: ConnectionLike) -> None:
        self._registry.disconnect(connection)

    async def _on_wake(self, event: WakeWordEvent) -> None:
        message = ListeningStartedMessage(
            trigger=event.trigger, detected_at=event.detected_at.isoformat()
        )
        await self._registry.broadcast(message.to_dict())

    async def _on_transcription(self, event: TranscriptionEvent) -> None:
        message = TranscriptMessage(
            text=event.text,
            confidence=event.confidence,
            transcribed_at=event.transcribed_at.isoformat(),
            trigger=event.wake_event.trigger,
        )
        await self._registry.broadcast(message.to_dict())
