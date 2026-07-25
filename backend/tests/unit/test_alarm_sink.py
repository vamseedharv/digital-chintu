"""AlarmNotificationSink tests (018_Alarms). Uses a fake TTS runtime (no
real piper-tts needed, same approach test_tts_runtime.py's own fake
engine takes) and monkeypatches `play_wav_bytes` so no real audio
playback happens — this suite only needs to prove the sink's own
fail-soft wiring, not audio_output.py's internals (see
test_audio_output.py for those)."""

from dataclasses import dataclass

import pytest

from app.core.notifications import alarm_sink as alarm_sink_module
from app.core.notifications.alarm_sink import AlarmNotificationSink
from app.core.voice.audio_output import AudioOutputUnavailable
from app.core.voice.tts_engine import TtsUnavailable
from app.domain.notifications import Notification

_WAV_BYTES = b"fake-wav-bytes"


@dataclass
class _FakeStatus:
    available: bool


class _FakeTtsRuntime:
    def __init__(self, *, available: bool, synthesize_error: Exception | None = None) -> None:
        self._available = available
        self._synthesize_error = synthesize_error
        self.received_text: list[str] = []

    @property
    def status(self) -> _FakeStatus:
        return _FakeStatus(available=self._available)

    def synthesize(self, text: str) -> bytes:
        self.received_text.append(text)
        if self._synthesize_error is not None:
            raise self._synthesize_error
        return _WAV_BYTES


@pytest.mark.asyncio
async def test_always_logs_regardless_of_tts_availability(caplog: pytest.LogCaptureFixture) -> None:
    sink = AlarmNotificationSink(tts_runtime=_FakeTtsRuntime(available=False))

    with caplog.at_level("INFO"):
        await sink.notify(Notification(title="Wake up", body="7:00 AM"))

    assert "Wake up" in caplog.text
    assert "7:00 AM" in caplog.text


@pytest.mark.asyncio
async def test_does_not_attempt_playback_when_tts_unavailable(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    play_calls: list[bytes] = []
    monkeypatch.setattr(
        alarm_sink_module, "play_wav_bytes", lambda audio, device: play_calls.append(audio)
    )
    sink = AlarmNotificationSink(tts_runtime=_FakeTtsRuntime(available=False))

    await sink.notify(Notification(title="Wake up", body="7:00 AM"))

    assert play_calls == []


@pytest.mark.asyncio
async def test_synthesizes_and_plays_when_tts_available(monkeypatch: pytest.MonkeyPatch) -> None:
    play_calls: list[tuple[bytes, str]] = []
    monkeypatch.setattr(
        alarm_sink_module,
        "play_wav_bytes",
        lambda audio, device: play_calls.append((audio, device)),
    )
    runtime = _FakeTtsRuntime(available=True)
    sink = AlarmNotificationSink(tts_runtime=runtime, audio_device="2")

    await sink.notify(Notification(title="Wake up", body="7:00 AM"))

    assert runtime.received_text == ["Alarm: Wake up"]
    assert play_calls == [(_WAV_BYTES, "2")]


@pytest.mark.asyncio
async def test_falls_back_to_logging_when_tts_synthesis_is_unavailable(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    play_calls: list[object] = []
    monkeypatch.setattr(alarm_sink_module, "play_wav_bytes", lambda *a, **k: play_calls.append(a))
    runtime = _FakeTtsRuntime(available=True, synthesize_error=TtsUnavailable("no voice loaded"))
    sink = AlarmNotificationSink(tts_runtime=runtime)

    await sink.notify(Notification(title="Wake up", body="7:00 AM"))  # must not raise

    assert play_calls == []


@pytest.mark.asyncio
async def test_falls_back_to_logging_when_playback_is_unavailable(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def _raise(*args: object, **kwargs: object) -> None:
        raise AudioOutputUnavailable("no output device")

    monkeypatch.setattr(alarm_sink_module, "play_wav_bytes", _raise)
    sink = AlarmNotificationSink(tts_runtime=_FakeTtsRuntime(available=True))

    await sink.notify(Notification(title="Wake up", body="7:00 AM"))  # must not raise


@pytest.mark.asyncio
async def test_an_unexpected_playback_error_does_not_propagate(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def _raise(*args: object, **kwargs: object) -> None:
        raise RuntimeError("something else broke")

    monkeypatch.setattr(alarm_sink_module, "play_wav_bytes", _raise)
    sink = AlarmNotificationSink(tts_runtime=_FakeTtsRuntime(available=True))

    await sink.notify(Notification(title="Wake up", body="7:00 AM"))  # must not raise


@pytest.mark.asyncio
async def test_an_empty_title_still_announces_generically(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    runtime = _FakeTtsRuntime(available=True)
    monkeypatch.setattr(alarm_sink_module, "play_wav_bytes", lambda *a, **k: None)
    sink = AlarmNotificationSink(tts_runtime=runtime)

    await sink.notify(Notification(title="", body=""))

    assert runtime.received_text == ["Alarm"]
