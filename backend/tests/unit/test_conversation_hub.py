"""ConversationHub tests — driven by publishing real events onto real
WakeWordEventBus/TranscriptionEventBus instances (mirroring how 011/012's
own tests exercise their buses) and a small fake MessageSink, so no real
WebSocket, audio hardware, or ML dependency is ever needed."""

import asyncio
from datetime import UTC, datetime
from typing import Literal

import pytest

from app.core.voice.conversation_hub import ConversationHub, ConversationState
from app.core.voice.events import WakeWordEvent, WakeWordEventBus
from app.core.voice.stt_events import TranscriptionEvent, TranscriptionEventBus


class _FakeSink:
    def __init__(self) -> None:
        self.messages: list[dict[str, object]] = []

    async def send_json(self, data: object) -> None:
        assert isinstance(data, dict)
        self.messages.append(data)


class _BrokenSink:
    async def send_json(self, data: object) -> None:
        raise RuntimeError("boom")


def _wake_event(trigger: Literal["audio", "manual", "browser"] = "manual") -> WakeWordEvent:
    return WakeWordEvent(
        model=None, confidence=1.0, detected_at=datetime.now(UTC), trigger=trigger, audio=None
    )


def _transcription_event(
    wake_event: WakeWordEvent, text: str = "turn on the lights"
) -> TranscriptionEvent:
    return TranscriptionEvent(
        text=text, confidence=None, transcribed_at=datetime.now(UTC), wake_event=wake_event
    )


def _make_hub(
    **overrides: object,
) -> tuple[ConversationHub, WakeWordEventBus, TranscriptionEventBus]:
    wake_bus = WakeWordEventBus()
    transcription_bus = TranscriptionEventBus()
    defaults: dict[str, object] = {
        "thinking_after_seconds": 0.02,
        "response_timeout_seconds": 0.05,
        "wake_bus": wake_bus,
        "transcription_bus": transcription_bus,
    }
    defaults.update(overrides)
    return ConversationHub(**defaults), wake_bus, transcription_bus  # type: ignore[arg-type]


@pytest.mark.asyncio
async def test_starts_idle() -> None:
    hub, _, _ = _make_hub()

    assert hub.state == ConversationState.IDLE
    assert hub.connection_count == 0


@pytest.mark.asyncio
async def test_registering_sends_the_current_state() -> None:
    hub, _, _ = _make_hub()
    sink = _FakeSink()

    await hub.register(sink)

    assert hub.connection_count == 1
    assert sink.messages == [{"type": "state", "state": "idle"}]


@pytest.mark.asyncio
async def test_unregistering_stops_further_broadcasts() -> None:
    hub, wake_bus, _ = _make_hub()
    sink = _FakeSink()
    await hub.register(sink)
    hub.unregister(sink)

    await hub.start()
    await wake_bus.publish(_wake_event())
    await asyncio.sleep(0.01)
    await hub.stop()

    assert hub.connection_count == 0
    assert sink.messages == [{"type": "state", "state": "idle"}]  # only the initial one


@pytest.mark.asyncio
async def test_a_full_turn_broadcasts_the_expected_message_sequence() -> None:
    hub, wake_bus, transcription_bus = _make_hub()
    sink = _FakeSink()
    await hub.register(sink)
    await hub.start()

    wake_event = _wake_event(trigger="audio")
    await wake_bus.publish(wake_event)
    state_after_wake: ConversationState = hub.state
    assert state_after_wake == ConversationState.LISTENING

    await transcription_bus.publish(_transcription_event(wake_event, text="hello there"))
    await hub.stop()

    state_after_turn: ConversationState = hub.state
    assert state_after_turn == ConversationState.IDLE
    assert sink.messages == [
        {"type": "state", "state": "idle"},
        {"type": "state", "state": "listening"},
        {"type": "transcript", "text": "hello there", "trigger": "audio"},
        {"type": "state", "state": "speaking"},
        {"type": "speak", "text": "hello there"},
        {"type": "state", "state": "idle"},
    ]


@pytest.mark.asyncio
async def test_a_manual_trigger_produces_the_same_sequence() -> None:
    hub, wake_bus, transcription_bus = _make_hub()
    sink = _FakeSink()
    await hub.register(sink)
    await hub.start()

    wake_event = _wake_event(trigger="manual")
    await wake_bus.publish(wake_event)
    await transcription_bus.publish(_transcription_event(wake_event, text="what's the weather"))
    await hub.stop()

    transcript_messages = [m for m in sink.messages if m["type"] == "transcript"]
    assert transcript_messages == [
        {"type": "transcript", "text": "what's the weather", "trigger": "manual"}
    ]


@pytest.mark.asyncio
async def test_no_transcript_within_the_timeout_reports_an_error() -> None:
    hub, wake_bus, _ = _make_hub(thinking_after_seconds=0.01, response_timeout_seconds=0.01)
    sink = _FakeSink()
    await hub.register(sink)
    await hub.start()

    await wake_bus.publish(_wake_event())
    await asyncio.sleep(0.1)
    await hub.stop()

    assert hub.state == ConversationState.IDLE
    states = [m["state"] for m in sink.messages if m["type"] == "state"]
    assert states == ["idle", "listening", "thinking", "idle"]
    errors = [m for m in sink.messages if m["type"] == "error"]
    assert len(errors) == 1
    assert "speech-to-text may be unavailable" in str(errors[0]["message"])


@pytest.mark.asyncio
async def test_a_transcript_arriving_cancels_the_pending_timeout() -> None:
    # thinking_after_seconds is long enough that, without cancellation, the
    # timeout task would still be pending when the transcript arrives.
    hub, wake_bus, transcription_bus = _make_hub(
        thinking_after_seconds=10.0, response_timeout_seconds=10.0
    )
    sink = _FakeSink()
    await hub.register(sink)
    await hub.start()

    wake_event = _wake_event()
    await wake_bus.publish(wake_event)
    await transcription_bus.publish(_transcription_event(wake_event))
    await hub.stop()

    states = [m["state"] for m in sink.messages if m["type"] == "state"]
    assert states == ["idle", "listening", "speaking", "idle"]  # no stray "thinking"
    assert not any(m["type"] == "error" for m in sink.messages)


@pytest.mark.asyncio
async def test_a_browser_triggered_turn_reports_the_browser_trigger() -> None:
    # Proves the hub needed zero code changes for the new "browser" trigger
    # (added for browser-mic upload turns) — it already reacts generically
    # to any WakeWordEvent/TranscriptionEvent regardless of trigger value.
    hub, wake_bus, transcription_bus = _make_hub()
    sink = _FakeSink()
    await hub.register(sink)
    await hub.start()

    wake_event = _wake_event(trigger="browser")
    await wake_bus.publish(wake_event)
    await transcription_bus.publish(_transcription_event(wake_event, text="turn off the lights"))
    await hub.stop()

    transcript_messages = [m for m in sink.messages if m["type"] == "transcript"]
    assert transcript_messages == [
        {"type": "transcript", "text": "turn off the lights", "trigger": "browser"}
    ]


@pytest.mark.asyncio
async def test_multiple_connections_all_receive_the_same_broadcasts() -> None:
    hub, wake_bus, transcription_bus = _make_hub()
    sink_a, sink_b = _FakeSink(), _FakeSink()
    await hub.register(sink_a)
    await hub.register(sink_b)
    await hub.start()

    wake_event = _wake_event()
    await wake_bus.publish(wake_event)
    await transcription_bus.publish(_transcription_event(wake_event))
    await hub.stop()

    assert sink_a.messages == sink_b.messages


@pytest.mark.asyncio
async def test_a_broken_connection_does_not_stop_others_from_receiving_broadcasts() -> None:
    hub, wake_bus, _ = _make_hub()
    good_sink = _FakeSink()
    await hub.register(_BrokenSink())
    await hub.register(good_sink)
    await hub.start()

    await wake_bus.publish(_wake_event())
    await hub.stop()

    states = [m["state"] for m in good_sink.messages if m["type"] == "state"]
    assert "listening" in states


@pytest.mark.asyncio
async def test_stop_unsubscribes_from_the_buses() -> None:
    hub, wake_bus, _ = _make_hub()
    sink = _FakeSink()
    await hub.register(sink)
    await hub.start()
    await hub.stop()

    await wake_bus.publish(_wake_event())

    assert hub.connection_count == 0
    assert hub.state == ConversationState.IDLE


@pytest.mark.asyncio
async def test_stop_before_start_is_a_safe_no_op() -> None:
    hub, _, _ = _make_hub()

    await hub.stop()

    assert hub.state == ConversationState.IDLE
