"""WakeWordRuntime tests. Tests that construct a runtime with no injected
engine/audio_source rely on `openwakeword`/`sounddevice` being unavailable
to exercise the real fail-soft path — the autouse fixture below forces
that deterministically via sys.modules, rather than relying on the real
dev/CI venv genuinely lacking them (this venv, as of 051_Browser_Wake_Word,
actually has the full `voice` extra installed). Every other test injects
a fake engine/audio_source, so it never touches the real import path and
is unaffected by this patch."""

import asyncio
import sys
from collections.abc import AsyncIterator

import pytest

from app.core.voice.engine import Detection
from app.core.voice.events import WakeWordEvent, WakeWordEventBus
from app.core.voice.runtime import WakeWordRuntime


@pytest.fixture(autouse=True)
def _force_voice_dependencies_unavailable(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setitem(sys.modules, "openwakeword", None)
    monkeypatch.setitem(sys.modules, "sounddevice", None)


class _FakeAudioSource:
    def __init__(self, frames: list[bytes]) -> None:
        self._frames = frames

    async def frames(self) -> AsyncIterator[bytes]:
        for frame in self._frames:
            yield frame
        # A real mic stream never ends on its own — block so the listen
        # loop only stops via cancellation (runtime.stop()), same as prod.
        await asyncio.Event().wait()


class _FakeEngine:
    def __init__(self, hits_on: set[bytes]) -> None:
        self._hits_on = hits_on

    def detect(self, frame: bytes) -> list[Detection]:
        if frame in self._hits_on:
            return [Detection(model="fake-model", confidence=0.9)]
        return []


def _make_runtime(**overrides: object) -> WakeWordRuntime:
    defaults: dict[str, object] = {"preroll_seconds": 1.0}
    defaults.update(overrides)
    return WakeWordRuntime(**defaults)  # type: ignore[arg-type]


async def _start(runtime: WakeWordRuntime, *, enabled: bool, **overrides: object) -> None:
    """`model_name`/`sensitivity` moved to `start()` in 031_Voice_Settings
    (see runtime.py's docstring) — this wrapper supplies test defaults so
    each call site only needs to override what it actually cares about."""
    defaults: dict[str, object] = {"model_name": "hey_jarvis", "sensitivity": 0.5}
    defaults.update(overrides)
    await runtime.start(enabled=enabled, **defaults)  # type: ignore[arg-type]


@pytest.mark.asyncio
async def test_disabled_via_settings_never_starts_listening() -> None:
    runtime = _make_runtime()

    await _start(runtime, enabled=False)

    assert runtime.status.listening is False
    assert runtime.status.enabled is False
    assert "disabled via settings" in (runtime.status.reason or "")
    await runtime.stop()  # must be a safe no-op


@pytest.mark.asyncio
async def test_missing_voice_dependencies_degrade_gracefully_instead_of_raising() -> None:
    # No engine/audio_source injected, and the module-level fixture above
    # forces openwakeword/sounddevice unavailable — start() must not raise.
    runtime = _make_runtime()

    await _start(runtime, enabled=True)

    assert runtime.status.listening is False
    assert runtime.status.enabled is True
    assert runtime.status.reason is not None
    await runtime.stop()


@pytest.mark.asyncio
async def test_stop_before_start_is_a_safe_no_op() -> None:
    runtime = _make_runtime()

    await runtime.stop()

    assert runtime.status.listening is False


@pytest.mark.asyncio
async def test_a_detection_publishes_an_event_with_the_preroll_buffer() -> None:
    frames = [b"A" * 2560, b"B" * 2560, b"C" * 2560]
    engine = _FakeEngine(hits_on={frames[-1]})
    audio_source = _FakeAudioSource(frames)
    bus = WakeWordEventBus()
    received: list[WakeWordEvent] = []
    got_event = asyncio.Event()

    async def listener(event: WakeWordEvent) -> None:
        received.append(event)
        got_event.set()

    bus.subscribe(listener)
    runtime = _make_runtime(event_bus=bus, engine=engine, audio_source=audio_source)

    await _start(runtime, enabled=True)
    assert runtime.status.listening is True
    assert runtime.status.model == "hey_jarvis"

    await asyncio.wait_for(got_event.wait(), timeout=1)
    await runtime.stop()

    assert len(received) == 1
    event = received[0]
    assert event.trigger == "audio"
    assert event.model == "fake-model"
    assert event.confidence == 0.9
    assert event.audio == b"".join(frames)


@pytest.mark.asyncio
async def test_no_detection_publishes_nothing() -> None:
    frames = [b"A" * 2560, b"B" * 2560]
    engine = _FakeEngine(hits_on=set())
    audio_source = _FakeAudioSource(frames)
    bus = WakeWordEventBus()
    received: list[WakeWordEvent] = []

    async def listener(event: WakeWordEvent) -> None:
        received.append(event)

    bus.subscribe(listener)
    runtime = _make_runtime(event_bus=bus, engine=engine, audio_source=audio_source)
    await _start(runtime, enabled=True)
    await asyncio.sleep(0.05)
    await runtime.stop()

    assert received == []


@pytest.mark.asyncio
async def test_a_crashing_engine_stops_listening_without_raising() -> None:
    class _CrashingEngine:
        def detect(self, frame: bytes) -> list[Detection]:
            raise RuntimeError("boom")

    audio_source = _FakeAudioSource([b"A" * 2560])
    runtime = _make_runtime(engine=_CrashingEngine(), audio_source=audio_source)

    await _start(runtime, enabled=True)
    assert runtime.status.listening is True

    # Give the listen loop a turn to run, hit the crash, and update status.
    for _ in range(50):
        if runtime.status.listening is False:
            break
        await asyncio.sleep(0.01)

    assert runtime.status.listening is False
    assert runtime.status.reason == "listen loop crashed — see backend logs"
    await runtime.stop()  # still a safe no-op afterward


@pytest.mark.asyncio
async def test_manual_trigger_works_regardless_of_listening_state() -> None:
    bus = WakeWordEventBus()
    received: list[WakeWordEvent] = []

    async def listener(event: WakeWordEvent) -> None:
        received.append(event)

    bus.subscribe(listener)
    runtime = _make_runtime(event_bus=bus)  # no engine/audio_source -> unavailable
    await _start(runtime, enabled=True)
    assert runtime.status.listening is False

    event = await runtime.trigger_manual()

    assert received == [event]
    assert event.trigger == "manual"
    assert event.model is None
    assert event.audio is None


@pytest.mark.asyncio
async def test_manual_trigger_works_when_disabled_via_settings() -> None:
    bus = WakeWordEventBus()
    runtime = _make_runtime(event_bus=bus)
    await _start(runtime, enabled=False)

    event = await runtime.trigger_manual()

    assert event.trigger == "manual"


@pytest.mark.asyncio
async def test_client_trigger_works_regardless_of_listening_state() -> None:
    """051_Browser_Wake_Word: a browser-detected wake word must always
    work, exactly like the manual push-to-talk trigger, without ever
    touching a server-side audio source."""
    bus = WakeWordEventBus()
    received: list[WakeWordEvent] = []

    async def listener(event: WakeWordEvent) -> None:
        received.append(event)

    bus.subscribe(listener)
    runtime = _make_runtime(event_bus=bus)  # no engine/audio_source -> unavailable
    await _start(runtime, enabled=True)
    assert runtime.status.listening is False

    event = await runtime.trigger_client(model="hey_jarvis", confidence=0.87)

    assert received == [event]
    assert event.trigger == "browser"
    assert event.model == "hey_jarvis"
    assert event.confidence == 0.87
    assert event.audio is None


@pytest.mark.asyncio
async def test_client_trigger_works_when_disabled_via_settings() -> None:
    bus = WakeWordEventBus()
    runtime = _make_runtime(event_bus=bus)
    await _start(runtime, enabled=False)

    event = await runtime.trigger_client(model=None, confidence=1.0)

    assert event.trigger == "browser"
    assert event.model is None


@pytest.mark.asyncio
async def test_a_bare_wake_word_provider_conformance_object_works_without_subclassing_engine() -> (
    None
):
    """052_Cloud_Voice_Endpoints: `WakeWordRuntime.__init__`'s `engine`
    parameter is typed as `WakeWordProvider` (app/core/voice/engine.py),
    not the concrete `WakeWordEngine` — proving this needs a fake that
    satisfies *nothing* except the Protocol's own
    `detect(frame) -> list[Detection]` shape, no inheritance, no extra
    surface. If this ever required `WakeWordEngine` specifically, mypy
    would reject the injection below."""

    class _MinimalWakeWordProvider:
        def detect(self, frame: bytes) -> list[Detection]:
            return [Detection(model="minimal", confidence=1.0)] if frame else []

    frames = [b"A" * 2560]
    audio_source = _FakeAudioSource(frames)
    bus = WakeWordEventBus()
    received: list[WakeWordEvent] = []
    got_event = asyncio.Event()

    async def listener(event: WakeWordEvent) -> None:
        received.append(event)
        got_event.set()

    bus.subscribe(listener)
    runtime = _make_runtime(
        event_bus=bus, engine=_MinimalWakeWordProvider(), audio_source=audio_source
    )

    await _start(runtime, enabled=True)
    await asyncio.wait_for(got_event.wait(), timeout=1)
    await runtime.stop()

    assert received[0].model == "minimal"
