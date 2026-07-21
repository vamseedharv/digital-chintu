"""Broadcasts voice-pipeline state to connected WebSocket clients — the
first WebSocket feature in this app (see
docs/architecture/04_API_GUIDELINES.md). Purely a passive observer of
`011`'s `wake_word_events` and `012`'s `transcription_events`; no changes
to either bus were needed, proving those interfaces hold up as real
extension points, not just in theory. See
docs/features/014_Conversation_UI.md, including why there's no intent
router yet: this echoes a transcript back through TTS rather than
generating a real response.
"""

import asyncio
import logging
from enum import StrEnum
from typing import Protocol

from app.core.voice.events import WakeWordEvent, WakeWordEventBus, wake_word_events
from app.core.voice.stt_events import (
    TranscriptionEvent,
    TranscriptionEventBus,
    transcription_events,
)

logger = logging.getLogger(__name__)


class ConversationState(StrEnum):
    IDLE = "idle"
    LISTENING = "listening"
    THINKING = "thinking"
    SPEAKING = "speaking"


class MessageSink(Protocol):
    """Structurally matches FastAPI's `WebSocket` (just `send_json`) so
    tests can use a small fake instead of a real socket connection."""

    async def send_json(self, data: object) -> None: ...


class ConversationHub:
    """Tracks one conversation-pipeline state machine, broadcasting every
    transition to all registered connections. `thinking_after_seconds`
    should be the real configured STT capture window
    (`Settings.stt_utterance_seconds`) — not a guess — since that's when
    `SttRuntime` actually finishes capturing and starts transcribing.
    `response_timeout_seconds` bounds how long to wait for a transcript
    before giving up and reporting an error (e.g. STT unavailable) instead
    of leaving clients showing "thinking" forever."""

    def __init__(
        self,
        *,
        thinking_after_seconds: float,
        response_timeout_seconds: float = 15.0,
        wake_bus: WakeWordEventBus = wake_word_events,
        transcription_bus: TranscriptionEventBus = transcription_events,
    ) -> None:
        self._thinking_after_seconds = thinking_after_seconds
        self._response_timeout_seconds = response_timeout_seconds
        self._wake_bus = wake_bus
        self._transcription_bus = transcription_bus

        self._connections: set[MessageSink] = set()
        self._state = ConversationState.IDLE
        self._timeout_task: asyncio.Task[None] | None = None
        self._subscribed = False

    @property
    def state(self) -> ConversationState:
        return self._state

    @property
    def connection_count(self) -> int:
        return len(self._connections)

    async def start(self) -> None:
        self._wake_bus.subscribe(self._on_wake)
        self._transcription_bus.subscribe(self._on_transcription)
        self._subscribed = True

    async def stop(self) -> None:
        if self._subscribed:
            self._wake_bus.unsubscribe(self._on_wake)
            self._transcription_bus.unsubscribe(self._on_transcription)
            self._subscribed = False
        self._cancel_timeout()
        self._connections.clear()

    async def register(self, sink: MessageSink) -> None:
        self._connections.add(sink)
        await self._send(sink, {"type": "state", "state": self._state.value})

    def unregister(self, sink: MessageSink) -> None:
        self._connections.discard(sink)

    async def _on_wake(self, event: WakeWordEvent) -> None:
        self._cancel_timeout()
        await self._set_state(ConversationState.LISTENING)
        self._timeout_task = asyncio.create_task(self._await_transcript_or_timeout())

    async def _await_transcript_or_timeout(self) -> None:
        try:
            await asyncio.sleep(self._thinking_after_seconds)
            await self._set_state(ConversationState.THINKING)
            await asyncio.sleep(self._response_timeout_seconds)
            await self._set_state(ConversationState.IDLE)
            await self._broadcast(
                {
                    "type": "error",
                    "message": "No transcript received — speech-to-text may be unavailable.",
                }
            )
        except asyncio.CancelledError:
            pass

    def _cancel_timeout(self) -> None:
        if self._timeout_task is not None:
            self._timeout_task.cancel()
            self._timeout_task = None

    async def _on_transcription(self, event: TranscriptionEvent) -> None:
        self._cancel_timeout()
        await self._broadcast(
            {"type": "transcript", "text": event.text, "trigger": event.wake_event.trigger}
        )
        # Echo mode: no intent router (015) exists yet, so the transcript
        # is spoken straight back rather than a real generated response —
        # see this module's docstring.
        await self._set_state(ConversationState.SPEAKING)
        await self._broadcast({"type": "speak", "text": event.text})
        await self._set_state(ConversationState.IDLE)

    async def _set_state(self, state: ConversationState) -> None:
        self._state = state
        await self._broadcast({"type": "state", "state": state.value})

    async def _broadcast(self, message: dict[str, object]) -> None:
        for sink in list(self._connections):
            await self._send(sink, message)

    async def _send(self, sink: MessageSink, message: dict[str, object]) -> None:
        try:
            await sink.send_json(message)
        except Exception:
            logger.exception("Failed to send to a conversation WS client; dropping it")
            self._connections.discard(sink)
