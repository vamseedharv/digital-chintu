"""IntentRouterRuntime tests — fresh WakeWordEventBus/TranscriptionEventBus/
IntentEventBus instances throughout (same pattern as
tests/unit/test_stt_runtime.py), so nothing here touches the real
process-wide transcription_events/intent_events singletons."""

from datetime import UTC, datetime

import pytest

from app.core.intent.events import IntentEventBus, IntentRoutedEvent
from app.core.intent.runtime import IntentRouterRuntime
from app.core.voice.events import WakeWordEvent
from app.core.voice.stt_events import TranscriptionEvent, TranscriptionEventBus
from app.domain.intent import IntentHandler
from app.services.intent_router_service import IntentRouterService


def _wake_event(trigger: str = "manual") -> WakeWordEvent:
    return WakeWordEvent(
        model=None, confidence=1.0, detected_at=datetime.now(UTC), trigger=trigger, audio=None  # type: ignore[arg-type]
    )


def _transcription_event(text: str) -> TranscriptionEvent:
    return TranscriptionEvent(
        text=text, confidence=0.9, transcribed_at=datetime.now(UTC), wake_event=_wake_event("audio")
    )


def _service_recognizing_everything(response: str = "handled") -> IntentRouterService:
    service = IntentRouterService()
    service.register(
        IntentHandler(name="anything", matcher=lambda _t: True, handle=lambda _t: response)
    )
    return service


def _make_runtime(
    service: IntentRouterService,
) -> tuple[IntentRouterRuntime, TranscriptionEventBus, IntentEventBus]:
    transcription_bus = TranscriptionEventBus()
    intent_bus = IntentEventBus()
    runtime = IntentRouterRuntime(
        service=service, transcription_bus=transcription_bus, intent_bus=intent_bus
    )
    return runtime, transcription_bus, intent_bus


@pytest.mark.asyncio
async def test_not_started_by_default() -> None:
    runtime, _, _ = _make_runtime(_service_recognizing_everything())

    assert runtime.started is False


@pytest.mark.asyncio
async def test_start_subscribes_and_stop_unsubscribes() -> None:
    runtime, transcription_bus, intent_bus = _make_runtime(_service_recognizing_everything())
    received: list[IntentRoutedEvent] = []

    async def listener(event: IntentRoutedEvent) -> None:
        received.append(event)

    intent_bus.subscribe(listener)

    await runtime.start()
    assert runtime.started is True
    await transcription_bus.publish(_transcription_event("hello"))
    assert len(received) == 1

    await runtime.stop()
    assert runtime.started is False
    await transcription_bus.publish(_transcription_event("hello again"))
    assert len(received) == 1  # no further delivery once stopped


@pytest.mark.asyncio
async def test_start_is_idempotent() -> None:
    runtime, transcription_bus, intent_bus = _make_runtime(_service_recognizing_everything())
    received: list[IntentRoutedEvent] = []

    async def listener(event: IntentRoutedEvent) -> None:
        received.append(event)

    intent_bus.subscribe(listener)

    await runtime.start()
    await runtime.start()
    await transcription_bus.publish(_transcription_event("hello"))

    assert len(received) == 1  # not double-subscribed


@pytest.mark.asyncio
async def test_stop_before_start_is_a_safe_no_op() -> None:
    runtime, _, _ = _make_runtime(_service_recognizing_everything())

    await runtime.stop()

    assert runtime.started is False


@pytest.mark.asyncio
async def test_published_event_carries_the_routed_result_and_the_originating_transcription() -> (
    None
):
    runtime, transcription_bus, intent_bus = _make_runtime(
        _service_recognizing_everything(response="Hello! How can I help you?")
    )
    received: list[IntentRoutedEvent] = []

    async def listener(event: IntentRoutedEvent) -> None:
        received.append(event)

    intent_bus.subscribe(listener)
    await runtime.start()

    transcription_event = _transcription_event("hi there")
    await transcription_bus.publish(transcription_event)

    assert len(received) == 1
    routed = received[0]
    assert routed.source_text == "hi there"
    assert routed.recognized is True
    assert routed.intent_name == "anything"
    assert routed.response_text == "Hello! How can I help you?"
    assert routed.transcription_event is transcription_event


@pytest.mark.asyncio
async def test_an_unrecognized_utterance_still_publishes_a_fallback_event() -> None:
    service = IntentRouterService()  # nothing registered
    runtime, transcription_bus, intent_bus = _make_runtime(service)
    received: list[IntentRoutedEvent] = []

    async def listener(event: IntentRoutedEvent) -> None:
        received.append(event)

    intent_bus.subscribe(listener)
    await runtime.start()

    await transcription_bus.publish(_transcription_event("turn on the lights"))

    assert len(received) == 1
    assert received[0].recognized is False
    assert received[0].intent_name is None
