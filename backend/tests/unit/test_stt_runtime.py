"""SttRuntime tests. `test_missing_voice_dependencies_degrade_gracefully...`
relies on `pywhispercpp` being unavailable to exercise the real ImportError
fail-soft path — the autouse fixture below forces that deterministically
via sys.modules, rather than relying on the real dev/CI venv genuinely
lacking it (this venv, as of 051_Browser_Wake_Word, actually has the full
`voice` extra installed). Everything else is driven by a fake engine and
audio frames read from the recorded (synthetic) fixture WAV — see
tests/fixtures/README.md — so it never touches the real import path and is
unaffected by this patch."""

import asyncio
import sys
import wave
from collections.abc import AsyncIterator
from datetime import UTC, datetime
from pathlib import Path

import pytest

from app.core.voice.audio import FRAME_BYTES, AudioUnavailable
from app.core.voice.events import WakeWordEvent, WakeWordEventBus
from app.core.voice.stt_engine import SttBusy, TranscriptionUnavailable
from app.core.voice.stt_events import TranscriptionEvent, TranscriptionEventBus
from app.core.voice.stt_runtime import SttRuntime, _whisper_language


@pytest.fixture(autouse=True)
def _force_pywhispercpp_unavailable(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setitem(sys.modules, "pywhispercpp", None)
    monkeypatch.setitem(sys.modules, "pywhispercpp.model", None)


_FIXTURE_PATH = Path(__file__).parent.parent / "fixtures" / "sample_utterance.wav"


def _load_fixture_frames() -> list[bytes]:
    with wave.open(str(_FIXTURE_PATH), "rb") as wav_file:
        pcm = wav_file.readframes(wav_file.getnframes())
    frame_count = len(pcm) // FRAME_BYTES
    return [pcm[i * FRAME_BYTES : (i + 1) * FRAME_BYTES] for i in range(frame_count)]


_FIXTURE_FRAMES = _load_fixture_frames()


class _FakeAudioSource:
    def __init__(self, frames: list[bytes]) -> None:
        self._frames = frames

    async def frames(self) -> AsyncIterator[bytes]:
        for frame in self._frames:
            yield frame
        await asyncio.Event().wait()  # a real mic stream never ends on its own


class _RaisingAudioSourceFactory:
    def __call__(self) -> _FakeAudioSource:
        raise AudioUnavailable("no usable audio input device: simulated failure")


class _FakeEngine:
    def __init__(self, text: str = "turn on the lights") -> None:
        self.text = text
        self.received_pcm: list[bytes] = []

    def transcribe(self, pcm: bytes) -> str:
        self.received_pcm.append(pcm)
        return self.text


def _wake_event(trigger: str = "audio") -> WakeWordEvent:
    return WakeWordEvent(
        model="hey_jarvis" if trigger == "audio" else None,
        confidence=0.9,
        detected_at=datetime.now(UTC),
        trigger=trigger,  # type: ignore[arg-type]
        audio=None,
    )


def _make_runtime(**overrides: object) -> SttRuntime:
    defaults: dict[str, object] = {"utterance_seconds": 0.5}
    defaults.update(overrides)
    return SttRuntime(**defaults)  # type: ignore[arg-type]


async def _start(runtime: SttRuntime, *, enabled: bool, **overrides: object) -> None:
    """`model_name` moved to `start()` in 031_Voice_Settings (see
    stt_runtime.py's docstring) — this wrapper supplies a test default so
    each call site only needs to override what it actually cares about."""
    defaults: dict[str, object] = {"model_name": "tiny.en"}
    defaults.update(overrides)
    await runtime.start(enabled=enabled, **defaults)  # type: ignore[arg-type]


@pytest.mark.parametrize(
    ("bcp47_tag", "expected"),
    # es-ES is one of this repo's two verified end-to-end languages for
    # 032_Multilingual (alongside English) — see docs/features/032_Multilingual.md.
    [("en-US", "en"), ("es-ES", "es"), ("hi-IN", "hi"), ("fr", "fr"), ("EN", "en")],
)
def test_whisper_language_strips_the_region_subtag(bcp47_tag: str, expected: str) -> None:
    assert _whisper_language(bcp47_tag) == expected


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("model_name", "bcp47_tag", "expected_language"),
    [
        # English and Spanish are this repo's two verified end-to-end
        # languages for 032_Multilingual — see docs/features/032_Multilingual.md.
        ("small", "en-US", "en"),
        ("small", "es-ES", "es"),
        ("base", "hi-IN", "hi"),
    ],
)
async def test_start_passes_the_derived_whisper_language_to_a_newly_constructed_engine(
    monkeypatch: pytest.MonkeyPatch, model_name: str, bcp47_tag: str, expected_language: str
) -> None:
    # No engine injected here on purpose — this proves start() itself
    # derives and forwards the language, which the fake-engine tests below
    # can't (they bypass SttEngine construction entirely by injecting one
    # directly). Patches the name as imported into stt_runtime, not the
    # class itself, so no real pywhispercpp model is loaded.
    captured: dict[str, object] = {}

    class _CapturingEngine:
        def __init__(self, model_name: str, language: str = "") -> None:
            captured["model_name"] = model_name
            captured["language"] = language

        def transcribe(self, pcm: bytes) -> str:
            return ""

    monkeypatch.setattr("app.core.voice.stt_runtime.SttEngine", _CapturingEngine)
    runtime = _make_runtime()

    await runtime.start(enabled=True, model_name=model_name, language=bcp47_tag)

    assert captured == {"model_name": model_name, "language": expected_language}
    await runtime.stop()


@pytest.mark.asyncio
async def test_disabled_via_settings_never_subscribes() -> None:
    wake_bus = WakeWordEventBus()
    runtime = _make_runtime(wake_bus=wake_bus)

    await _start(runtime, enabled=False)

    assert runtime.status.available is False
    assert runtime.status.enabled is False
    assert "disabled via settings" in (runtime.status.reason or "")
    await runtime.stop()  # must be a safe no-op


@pytest.mark.asyncio
async def test_missing_voice_dependencies_degrade_gracefully_instead_of_raising() -> None:
    # No engine injected, and the module-level fixture above forces
    # pywhispercpp unavailable — start() must not raise.
    runtime = _make_runtime()

    await _start(runtime, enabled=True)

    assert runtime.status.available is False
    assert runtime.status.enabled is True
    assert runtime.status.reason is not None
    await runtime.stop()


@pytest.mark.asyncio
async def test_stop_before_start_is_a_safe_no_op() -> None:
    runtime = _make_runtime()

    await runtime.stop()

    assert runtime.status.available is False


@pytest.mark.asyncio
async def test_a_wake_event_triggers_capture_and_publishes_a_transcription() -> None:
    engine = _FakeEngine(text="turn on the lights")
    wake_bus = WakeWordEventBus()
    transcription_bus = TranscriptionEventBus()
    received: list[TranscriptionEvent] = []
    got_event = asyncio.Event()

    async def listener(event: TranscriptionEvent) -> None:
        received.append(event)
        got_event.set()

    transcription_bus.subscribe(listener)
    runtime = _make_runtime(
        engine=engine,
        wake_bus=wake_bus,
        transcription_bus=transcription_bus,
        audio_source_factory=lambda: _FakeAudioSource(_FIXTURE_FRAMES),
    )
    await _start(runtime, enabled=True)
    assert runtime.status.available is True
    assert runtime.status.model == "tiny.en"

    wake_event = _wake_event()
    await wake_bus.publish(wake_event)
    await asyncio.wait_for(got_event.wait(), timeout=1)
    await runtime.stop()

    assert len(received) == 1
    event = received[0]
    assert event.text == "turn on the lights"
    assert event.wake_event is wake_event
    assert engine.received_pcm == [b"".join(_FIXTURE_FRAMES[:6])]  # 0.5s @ 80ms/frame
    assert runtime.status.last_transcription == "turn on the lights"
    assert runtime.status.last_transcribed_at == event.transcribed_at


@pytest.mark.asyncio
async def test_a_manual_trigger_wake_event_also_produces_a_transcription() -> None:
    engine = _FakeEngine(text="what's the weather")
    wake_bus = WakeWordEventBus()
    transcription_bus = TranscriptionEventBus()
    received: list[TranscriptionEvent] = []
    got_event = asyncio.Event()

    async def listener(event: TranscriptionEvent) -> None:
        received.append(event)
        got_event.set()

    transcription_bus.subscribe(listener)
    runtime = _make_runtime(
        engine=engine,
        wake_bus=wake_bus,
        transcription_bus=transcription_bus,
        audio_source_factory=lambda: _FakeAudioSource(_FIXTURE_FRAMES),
    )
    await _start(runtime, enabled=True)

    await wake_bus.publish(_wake_event(trigger="manual"))
    await asyncio.wait_for(got_event.wait(), timeout=1)
    await runtime.stop()

    assert received[0].text == "what's the weather"
    assert received[0].wake_event.trigger == "manual"


@pytest.mark.asyncio
async def test_an_empty_transcription_publishes_nothing() -> None:
    engine = _FakeEngine(text="")
    wake_bus = WakeWordEventBus()
    transcription_bus = TranscriptionEventBus()
    received: list[TranscriptionEvent] = []

    async def listener(event: TranscriptionEvent) -> None:
        received.append(event)

    transcription_bus.subscribe(listener)
    runtime = _make_runtime(
        engine=engine,
        wake_bus=wake_bus,
        transcription_bus=transcription_bus,
        audio_source_factory=lambda: _FakeAudioSource(_FIXTURE_FRAMES),
    )
    await _start(runtime, enabled=True)

    await wake_bus.publish(_wake_event())
    await asyncio.sleep(0.2)
    await runtime.stop()

    assert received == []
    assert runtime.status.last_transcription is None


@pytest.mark.asyncio
async def test_overlapping_wake_events_are_ignored_while_already_capturing() -> None:
    engine = _FakeEngine(text="hello")
    wake_bus = WakeWordEventBus()
    transcription_bus = TranscriptionEventBus()
    received: list[TranscriptionEvent] = []

    async def listener(event: TranscriptionEvent) -> None:
        received.append(event)

    transcription_bus.subscribe(listener)
    runtime = _make_runtime(
        engine=engine,
        wake_bus=wake_bus,
        transcription_bus=transcription_bus,
        audio_source_factory=lambda: _FakeAudioSource(_FIXTURE_FRAMES),
    )
    await _start(runtime, enabled=True)

    await wake_bus.publish(_wake_event())
    await wake_bus.publish(_wake_event())  # should be dropped — already capturing
    await asyncio.sleep(0.3)
    await runtime.stop()

    assert len(received) == 1


@pytest.mark.asyncio
async def test_a_crashing_engine_does_not_raise_and_resets_for_the_next_wake() -> None:
    class _CrashingEngine:
        def __init__(self) -> None:
            self.call_count = 0

        def transcribe(self, pcm: bytes) -> str:
            self.call_count += 1
            raise RuntimeError("boom")

    engine = _CrashingEngine()
    wake_bus = WakeWordEventBus()
    runtime = _make_runtime(
        engine=engine,
        wake_bus=wake_bus,
        audio_source_factory=lambda: _FakeAudioSource(_FIXTURE_FRAMES),
    )
    await _start(runtime, enabled=True)

    await wake_bus.publish(_wake_event())
    await asyncio.sleep(0.1)
    assert engine.call_count == 1
    assert runtime.status.last_transcription is None

    # The crash must have reset _capturing (not left it stuck True), so a
    # second wake event still triggers a new capture attempt.
    await wake_bus.publish(_wake_event())
    await asyncio.sleep(0.1)
    await runtime.stop()

    assert engine.call_count == 2


@pytest.mark.asyncio
async def test_audio_capture_failure_degrades_gracefully_without_raising() -> None:
    engine = _FakeEngine()
    wake_bus = WakeWordEventBus()
    runtime = _make_runtime(
        engine=engine, wake_bus=wake_bus, audio_source_factory=_RaisingAudioSourceFactory()
    )
    await _start(runtime, enabled=True)

    await wake_bus.publish(_wake_event())
    await asyncio.sleep(0.1)

    assert runtime.status.last_transcription is None
    await runtime.stop()


@pytest.mark.asyncio
async def test_a_browser_trigger_wake_event_does_not_open_a_server_mic() -> None:
    """051_Browser_Wake_Word: `_on_wake` must skip its own capture entirely
    for trigger="browser" — the browser will POST the audio directly via
    `transcribe_audio()` instead. Uses a raising audio_source_factory to
    prove it's genuinely never called, not just that no transcript arrives."""
    engine = _FakeEngine(text="should never be called")
    wake_bus = WakeWordEventBus()
    transcription_bus = TranscriptionEventBus()
    received: list[TranscriptionEvent] = []

    async def listener(event: TranscriptionEvent) -> None:
        received.append(event)

    transcription_bus.subscribe(listener)
    runtime = _make_runtime(
        engine=engine,
        wake_bus=wake_bus,
        transcription_bus=transcription_bus,
        audio_source_factory=_RaisingAudioSourceFactory(),
    )
    await _start(runtime, enabled=True)

    await wake_bus.publish(_wake_event(trigger="browser"))
    await asyncio.sleep(0.1)
    await runtime.stop()

    assert received == []
    assert engine.received_pcm == []


@pytest.mark.asyncio
async def test_transcribe_audio_publishes_a_transcription_event() -> None:
    """051_Browser_Wake_Word: the synchronous-HTTP counterpart to the
    bus-driven `_on_wake` path — same publish behavior, different trigger."""
    engine = _FakeEngine(text="hey chintu")
    transcription_bus = TranscriptionEventBus()
    received: list[TranscriptionEvent] = []

    async def listener(event: TranscriptionEvent) -> None:
        received.append(event)

    transcription_bus.subscribe(listener)
    runtime = _make_runtime(engine=engine, transcription_bus=transcription_bus)
    await _start(runtime, enabled=True)

    wake_event = _wake_event(trigger="browser")
    text = await runtime.transcribe_audio(b"\x00\x01" * 100, wake_event)

    assert text == "hey chintu"
    assert engine.received_pcm == [b"\x00\x01" * 100]
    assert received == [
        TranscriptionEvent(
            text="hey chintu",
            confidence=None,
            transcribed_at=received[0].transcribed_at,
            wake_event=wake_event,
        )
    ]
    assert runtime.status.last_transcription == "hey chintu"


@pytest.mark.asyncio
async def test_transcribe_audio_returns_none_for_an_empty_transcription() -> None:
    engine = _FakeEngine(text="")
    transcription_bus = TranscriptionEventBus()
    received: list[TranscriptionEvent] = []

    async def listener(event: TranscriptionEvent) -> None:
        received.append(event)

    transcription_bus.subscribe(listener)
    runtime = _make_runtime(engine=engine, transcription_bus=transcription_bus)
    await _start(runtime, enabled=True)

    text = await runtime.transcribe_audio(b"\x00\x01", _wake_event(trigger="browser"))

    assert text is None
    assert received == []


@pytest.mark.asyncio
async def test_transcribe_audio_raises_when_stt_is_not_available() -> None:
    runtime = _make_runtime()
    await _start(runtime, enabled=False)

    with pytest.raises(TranscriptionUnavailable):
        await runtime.transcribe_audio(b"\x00\x01", _wake_event(trigger="browser"))


@pytest.mark.asyncio
async def test_transcribe_audio_raises_when_already_capturing() -> None:
    """The single-flight `_capturing` mutex must reject a concurrent
    upload rather than silently stalling it — there's a real HTTP client
    waiting on this call, unlike the fire-and-forget `_on_wake` path."""

    class _SlowEngine:
        def __init__(self) -> None:
            self.entered = asyncio.Event()
            self.release = asyncio.Event()

        def transcribe(self, pcm: bytes) -> str:
            self.entered.set()
            # Blocks the worker thread until released — safe here since
            # `transcribe_audio` runs it via asyncio.to_thread.
            import time

            while not self.release.is_set():
                time.sleep(0.01)
            return "done"

    engine = _SlowEngine()
    runtime = _make_runtime(engine=engine)
    await _start(runtime, enabled=True)

    first = asyncio.create_task(runtime.transcribe_audio(b"\x00\x01", _wake_event("browser")))
    await asyncio.wait_for(engine.entered.wait(), timeout=1)

    with pytest.raises(SttBusy):
        await runtime.transcribe_audio(b"\x00\x01", _wake_event("browser"))

    engine.release.set()
    await first


@pytest.mark.asyncio
async def test_a_bare_speech_provider_conformance_object_works_without_subclassing_sttengine() -> (
    None
):
    """052_Cloud_Voice_Endpoints: `SttRuntime.__init__`'s `engine` parameter
    is typed as `SpeechProvider` (app/core/voice/stt_engine.py), not the
    concrete `SttEngine` — proving this needs a fake that satisfies
    *nothing* except the Protocol's own `transcribe(pcm) -> str` shape, no
    inheritance, no extra surface. If this ever required `SttEngine`
    specifically, mypy would reject the injection below."""

    class _MinimalSpeechProvider:
        def transcribe(self, pcm: bytes) -> str:
            return f"heard {len(pcm)} bytes"

    runtime = _make_runtime(engine=_MinimalSpeechProvider())
    await _start(runtime, enabled=True)

    text = await runtime.transcribe_audio(b"\x00\x01\x02\x03", _wake_event("browser"))

    assert text == "heard 4 bytes"
