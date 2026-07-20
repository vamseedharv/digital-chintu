"""TtsRuntime tests. `test_missing_voice_dependencies_degrade_gracefully...`
relies on piper-tts genuinely not being installed in this dev/CI venv to
exercise the real ImportError fail-soft path. Everything else is driven by
a fake engine — no real piper-tts or synthesis is needed. Audio-output
assertions check WAV *structure* (valid format, non-empty frames), not
subjective speech quality, per docs/features/013_Text_To_Speech.md."""

import wave
from io import BytesIO
from pathlib import Path

import pytest

from app.core.voice.tts_engine import TtsUnavailable
from app.core.voice.tts_runtime import TtsRuntime

_FIXTURE_PATH = Path(__file__).parent.parent / "fixtures" / "sample_utterance.wav"
_FIXTURE_WAV_BYTES = _FIXTURE_PATH.read_bytes()


class _FakeEngine:
    def __init__(self, audio: bytes = _FIXTURE_WAV_BYTES) -> None:
        self.audio = audio
        self.received_text: list[str] = []

    def synthesize(self, text: str) -> bytes:
        self.received_text.append(text)
        return self.audio


def _make_runtime(**overrides: object) -> TtsRuntime:
    defaults: dict[str, object] = {"models_dir": "./data/piper-voices"}
    defaults.update(overrides)
    return TtsRuntime(**defaults)  # type: ignore[arg-type]


@pytest.mark.asyncio
async def test_disabled_via_settings_is_never_available() -> None:
    runtime = _make_runtime()

    await runtime.start(enabled=False, voice="en_US-lessac-low")

    assert runtime.status.available is False
    assert runtime.status.enabled is False
    assert "disabled via settings" in (runtime.status.reason or "")
    await runtime.stop()  # must be a safe no-op


@pytest.mark.asyncio
async def test_missing_voice_dependencies_degrade_gracefully_instead_of_raising() -> None:
    # No engine injected, and piper-tts genuinely isn't installed in this
    # venv (see backend/pyproject.toml's `voice` extra) — start() must not raise.
    runtime = _make_runtime()

    await runtime.start(enabled=True, voice="en_US-lessac-low")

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
async def test_synthesize_raises_when_unavailable() -> None:
    runtime = _make_runtime()
    await runtime.start(enabled=True, voice="en_US-lessac-low")

    with pytest.raises(TtsUnavailable):
        runtime.synthesize("hello")


@pytest.mark.asyncio
async def test_synthesize_returns_valid_wav_audio_from_the_engine() -> None:
    engine = _FakeEngine()
    runtime = _make_runtime(engine=engine)
    await runtime.start(enabled=True, voice="en_US-lessac-low")

    assert runtime.status.available is True
    assert runtime.status.voice == "en_US-lessac-low"

    audio = runtime.synthesize("turn on the lights")

    assert engine.received_text == ["turn on the lights"]
    assert audio == _FIXTURE_WAV_BYTES
    # Structural validity, not a subjective quality check.
    with wave.open(BytesIO(audio), "rb") as wav_file:
        assert wav_file.getnchannels() == 1
        assert wav_file.getsampwidth() == 2
        assert wav_file.getnframes() > 0


@pytest.mark.asyncio
async def test_stop_clears_availability() -> None:
    engine = _FakeEngine()
    runtime = _make_runtime(engine=engine)
    await runtime.start(enabled=True, voice="en_US-lessac-low")
    assert runtime.status.available is True

    await runtime.stop()

    assert runtime.status.available is False
    with pytest.raises(TtsUnavailable):
        runtime.synthesize("hello")
