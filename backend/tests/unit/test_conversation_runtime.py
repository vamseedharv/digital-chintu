"""ConversationRuntime tests. Uses fresh WakeWordEventBus/TranscriptionEventBus
instances (same pattern as tests/unit/test_voice_runtime.py) and a tiny fake
connection object — no real WebSocket/TestClient needed."""

import asyncio
from datetime import UTC, datetime

import pytest

from app.core.voice.conversation import ConversationRuntime
from app.core.voice.events import WakeWordEvent, WakeWordEventBus
from app.core.voice.stt_events import TranscriptionEvent, TranscriptionEventBus


class _FakeConnection:
    def __init__(self, *, fail: bool = False) -> None:
        self.received: list[dict[str, object]] = []
        self._fail = fail

    async def send_json(self, data: dict[str, object]) -> None:
        if self._fail:
            raise RuntimeError("connection closed")
        self.received.append(data)


def _wake_event(trigger: str = "manual") -> WakeWordEvent:
    return WakeWordEvent(
        model=None, confidence=1.0, detected_at=datetime.now(UTC), trigger=trigger, audio=None  # type: ignore[arg-type]
    )


def _transcription_event(text: str = "turn on the lights") -> TranscriptionEvent:
    return TranscriptionEvent(
        text=text,
        confidence=0.9,
        transcribed_at=datetime.now(UTC),
        wake_event=_wake_event("audio"),
    )


def _make_runtime() -> tuple[ConversationRuntime, WakeWordEventBus, TranscriptionEventBus]:
    wake_bus = WakeWordEventBus()
    transcription_bus = TranscriptionEventBus()
    # heartbeat_interval_seconds=None: these tests exercise fan-out logic,
    # not the 052c heartbeat sweep (see test_ws_registry.py for that) — most
    # never call stop(), so a real interval would leak a background sleep
    # task past the end of the test.
    runtime = ConversationRuntime(
        wake_bus=wake_bus, transcription_bus=transcription_bus, heartbeat_interval_seconds=None
    )
    return runtime, wake_bus, transcription_bus


@pytest.mark.asyncio
async def test_a_connected_client_receives_a_listening_started_message_on_wake() -> None:
    runtime, wake_bus, _ = _make_runtime()
    connection = _FakeConnection()
    runtime.connect(connection)
    await runtime.start()

    await wake_bus.publish(_wake_event("audio"))

    assert connection.received == [
        {
            "type": "listening_started",
            "trigger": "audio",
            "detected_at": connection.received[0]["detected_at"],
        }
    ]


@pytest.mark.asyncio
async def test_a_connected_client_receives_a_transcript_message() -> None:
    runtime, _, transcription_bus = _make_runtime()
    connection = _FakeConnection()
    runtime.connect(connection)
    await runtime.start()

    await transcription_bus.publish(_transcription_event("hello there"))

    assert len(connection.received) == 1
    message = connection.received[0]
    assert message["type"] == "transcript"
    assert message["text"] == "hello there"
    assert message["confidence"] == 0.9
    assert message["trigger"] == "audio"


@pytest.mark.asyncio
async def test_events_before_start_are_not_delivered() -> None:
    runtime, wake_bus, _ = _make_runtime()
    connection = _FakeConnection()
    runtime.connect(connection)

    await wake_bus.publish(_wake_event())

    assert connection.received == []


@pytest.mark.asyncio
async def test_events_after_stop_are_not_delivered() -> None:
    runtime, wake_bus, _ = _make_runtime()
    connection = _FakeConnection()
    runtime.connect(connection)
    await runtime.start()
    await runtime.stop()

    await wake_bus.publish(_wake_event())

    assert connection.received == []


@pytest.mark.asyncio
async def test_disconnecting_stops_delivery_to_that_connection_only() -> None:
    runtime, wake_bus, _ = _make_runtime()
    connection_a = _FakeConnection()
    connection_b = _FakeConnection()
    runtime.connect(connection_a)
    runtime.connect(connection_b)
    await runtime.start()

    runtime.disconnect(connection_a)
    await wake_bus.publish(_wake_event())

    assert connection_a.received == []
    assert len(connection_b.received) == 1


@pytest.mark.asyncio
async def test_a_failing_connection_is_dropped_without_affecting_others() -> None:
    runtime, wake_bus, _ = _make_runtime()
    broken = _FakeConnection(fail=True)
    working = _FakeConnection()
    runtime.connect(broken)
    runtime.connect(working)
    await runtime.start()

    await wake_bus.publish(_wake_event())
    assert len(working.received) == 1

    # The broken connection was silently dropped after its first failure —
    # a second event should only ever reach `working`.
    await wake_bus.publish(_wake_event())
    assert len(working.received) == 2


@pytest.mark.asyncio
async def test_stop_unsubscribes_and_clears_connections() -> None:
    runtime, wake_bus, transcription_bus = _make_runtime()
    connection = _FakeConnection()
    runtime.connect(connection)
    await runtime.start()

    await runtime.stop()

    assert not wake_bus._listeners
    assert not transcription_bus._listeners


@pytest.mark.asyncio
async def test_start_is_idempotent_and_does_not_double_subscribe() -> None:
    runtime, wake_bus, _ = _make_runtime()
    connection = _FakeConnection()
    runtime.connect(connection)
    await runtime.start()
    await runtime.start()

    await wake_bus.publish(_wake_event())

    assert len(connection.received) == 1


@pytest.mark.asyncio
async def test_the_heartbeat_interval_is_threaded_through_to_the_shared_registry() -> None:
    # 052_Cloud_Voice_Endpoints (052c): proves ConversationRuntime's own
    # heartbeat_interval_seconds constructor param actually reaches the
    # underlying ConnectionRegistry (see app/core/ws_registry.py for the
    # heartbeat mechanism itself, and its own test_ws_registry.py for full
    # coverage of that mechanism in isolation).
    wake_bus = WakeWordEventBus()
    transcription_bus = TranscriptionEventBus()
    runtime = ConversationRuntime(
        wake_bus=wake_bus, transcription_bus=transcription_bus, heartbeat_interval_seconds=0.01
    )
    connection = _FakeConnection()
    runtime.connect(connection)

    await runtime.start()
    try:
        async with asyncio.timeout(1):
            while len(connection.received) < 2:
                await asyncio.sleep(0.005)
    finally:
        await runtime.stop()

    assert all(message == {"type": "heartbeat"} for message in connection.received)
