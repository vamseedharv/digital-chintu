"""Bridges the existing wake-word/STT event buses to WebSocket-connected
conversation clients. This is the visible front-end's backend half —
`014_Conversation_UI` — and deliberately makes **no changes** to
`app/core/voice/{runtime,events,stt_runtime,stt_events,tts_runtime}.py`:
same "consumer of the existing design" precedent `012`/`013` already set
(see their own module docstrings). TTS stays request-driven and is called
directly by the frontend (`POST /api/v1/tts/speak`), not from here — this
module only ever *reads* wake-word/STT events, it never triggers speech.

`ConversationRuntime` holds no reference to a real `starlette.websockets.
WebSocket` type on purpose (`ConnectionLike` is a minimal Protocol) so unit
tests can drive it with a small fake — no TestClient/real socket needed."""

import logging
from dataclasses import dataclass
from typing import Protocol

from app.core.voice.events import WakeWordEvent, WakeWordEventBus, wake_word_events
from app.core.voice.stt_events import (
    TranscriptionEvent,
    TranscriptionEventBus,
    transcription_events,
)

logger = logging.getLogger(__name__)


class ConnectionLike(Protocol):
    """The one method this module needs from a WebSocket connection.
    `starlette.websockets.WebSocket` satisfies this structurally."""

    async def send_json(self, data: dict[str, object]) -> None: ...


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
    ) -> None:
        self._wake_bus = wake_bus
        self._transcription_bus = transcription_bus
        self._connections: set[ConnectionLike] = set()
        self._started = False

    async def start(self) -> None:
        if self._started:
            return
        self._wake_bus.subscribe(self._on_wake)
        self._transcription_bus.subscribe(self._on_transcription)
        self._started = True

    async def stop(self) -> None:
        if self._started:
            self._wake_bus.unsubscribe(self._on_wake)
            self._transcription_bus.unsubscribe(self._on_transcription)
            self._started = False
        self._connections.clear()

    def connect(self, connection: ConnectionLike) -> None:
        self._connections.add(connection)

    def disconnect(self, connection: ConnectionLike) -> None:
        self._connections.discard(connection)

    async def _on_wake(self, event: WakeWordEvent) -> None:
        message = ListeningStartedMessage(
            trigger=event.trigger, detected_at=event.detected_at.isoformat()
        )
        await self._broadcast(message.to_dict())

    async def _on_transcription(self, event: TranscriptionEvent) -> None:
        message = TranscriptMessage(
            text=event.text,
            confidence=event.confidence,
            transcribed_at=event.transcribed_at.isoformat(),
            trigger=event.wake_event.trigger,
        )
        await self._broadcast(message.to_dict())

    async def _broadcast(self, data: dict[str, object]) -> None:
        for connection in list(self._connections):
            try:
                await connection.send_json(data)
            except Exception:
                logger.exception("Conversation WebSocket send failed; dropping connection")
                self._connections.discard(connection)
