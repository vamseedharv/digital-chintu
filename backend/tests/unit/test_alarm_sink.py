"""AlarmNotificationSink tests (018_Alarms, updated for 029_Notifications).
Uses a fake TTS runtime (no real piper-tts needed, same approach
test_tts_runtime.py's own fake engine takes), a fake wrapped
`NotificationSink` (proving delegation instead of asserting on log
output, now that the sink delegates to whatever real `NotificationSink`
029_Notifications wires in rather than logging directly), and
monkeypatches `play_wav_bytes` so no real audio playback happens — this
suite only needs to prove the sink's own fail-soft wiring, not
audio_output.py's internals (see test_audio_output.py for those)."""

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


class _FakeSink:
    def __init__(self) -> None:
        self.notifications: list[Notification] = []

    async def notify(self, notification: Notification) -> None:
        self.notifications.append(notification)


@pytest.mark.asyncio
async def test_always_delegates_to_the_wrapped_sink_regardless_of_tts_availability() -> None:
    wrapped = _FakeSink()
    sink = AlarmNotificationSink(sink=wrapped, tts_runtime=_FakeTtsRuntime(available=False))
    notification = Notification(title="Wake up", body="7:00 AM", source="alarm")

    await sink.notify(notification)

    assert wrapped.notifications == [notification]


@pytest.mark.asyncio
async def test_does_not_attempt_playback_when_tts_unavailable(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    play_calls: list[bytes] = []
    monkeypatch.setattr(
        alarm_sink_module, "play_wav_bytes", lambda audio, device: play_calls.append(audio)
    )
    sink = AlarmNotificationSink(sink=_FakeSink(), tts_runtime=_FakeTtsRuntime(available=False))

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
    sink = AlarmNotificationSink(sink=_FakeSink(), tts_runtime=runtime, audio_device="2")

    await sink.notify(Notification(title="Wake up", body="7:00 AM"))

    assert runtime.received_text == ["Alarm: Wake up"]
    assert play_calls == [(_WAV_BYTES, "2")]


@pytest.mark.asyncio
async def test_falls_back_to_delegate_only_when_tts_synthesis_is_unavailable(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    play_calls: list[object] = []
    monkeypatch.setattr(alarm_sink_module, "play_wav_bytes", lambda *a, **k: play_calls.append(a))
    runtime = _FakeTtsRuntime(available=True, synthesize_error=TtsUnavailable("no voice loaded"))
    wrapped = _FakeSink()
    sink = AlarmNotificationSink(sink=wrapped, tts_runtime=runtime)

    await sink.notify(Notification(title="Wake up", body="7:00 AM"))  # must not raise

    assert play_calls == []
    assert len(wrapped.notifications) == 1


@pytest.mark.asyncio
async def test_falls_back_to_delegate_only_when_playback_is_unavailable(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def _raise(*args: object, **kwargs: object) -> None:
        raise AudioOutputUnavailable("no output device")

    monkeypatch.setattr(alarm_sink_module, "play_wav_bytes", _raise)
    sink = AlarmNotificationSink(sink=_FakeSink(), tts_runtime=_FakeTtsRuntime(available=True))

    await sink.notify(Notification(title="Wake up", body="7:00 AM"))  # must not raise


@pytest.mark.asyncio
async def test_an_unexpected_playback_error_does_not_propagate(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def _raise(*args: object, **kwargs: object) -> None:
        raise RuntimeError("something else broke")

    monkeypatch.setattr(alarm_sink_module, "play_wav_bytes", _raise)
    sink = AlarmNotificationSink(sink=_FakeSink(), tts_runtime=_FakeTtsRuntime(available=True))

    await sink.notify(Notification(title="Wake up", body="7:00 AM"))  # must not raise


@pytest.mark.asyncio
async def test_an_empty_title_still_announces_generically(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    runtime = _FakeTtsRuntime(available=True)
    monkeypatch.setattr(alarm_sink_module, "play_wav_bytes", lambda *a, **k: None)
    sink = AlarmNotificationSink(sink=_FakeSink(), tts_runtime=runtime)

    await sink.notify(Notification(title="", body=""))

    assert runtime.received_text == ["Alarm"]


@pytest.mark.asyncio
async def test_wrapped_sink_failure_propagates_before_any_tts_attempt(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The wrapped sink is called first — if it raises, this decorator
    doesn't swallow it (unlike TTS/playback failures, which are
    intentionally fail-soft, see the module docstring); the scheduler
    sweep calling this sink is itself responsible for catching per-
    notification failures, same as ReminderRuntime/AlarmRuntime already
    do around every notify() call."""

    class _RaisingSink:
        async def notify(self, notification: Notification) -> None:
            raise RuntimeError("delivery failed")

    play_calls: list[object] = []
    monkeypatch.setattr(alarm_sink_module, "play_wav_bytes", lambda *a, **k: play_calls.append(a))
    sink = AlarmNotificationSink(sink=_RaisingSink(), tts_runtime=_FakeTtsRuntime(available=True))

    with pytest.raises(RuntimeError, match="delivery failed"):
        await sink.notify(Notification(title="Wake up", body="7:00 AM"))

    assert play_calls == []
