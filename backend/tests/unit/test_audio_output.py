"""AudioOutputUnavailable/play_wav_bytes tests (018_Alarms). No real
audio hardware needed: `sounddevice.play`/`.wait` are monkeypatched out
rather than actually opening a real output device, and the "missing
dependency" case is exercised by monkeypatching `builtins.__import__` to
raise — deterministic regardless of whether the `voice` extra happens to
be installed in the environment running this suite (unlike some of this
app's other opt-in-dependency tests, which do rely on that; see
test_tts_runtime.py's own docstring)."""

import io
import wave
from pathlib import Path

import pytest

from app.core.voice.audio_output import AudioOutputUnavailable, play_wav_bytes

_FIXTURE_PATH = Path(__file__).parent.parent / "fixtures" / "sample_utterance.wav"
_FIXTURE_WAV_BYTES = _FIXTURE_PATH.read_bytes()


def _make_wav_bytes(
    *, sample_width: int = 2, channels: int = 1, sample_rate: int = 16_000
) -> bytes:
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as wav_file:
        wav_file.setnchannels(channels)
        wav_file.setsampwidth(sample_width)
        wav_file.setframerate(sample_rate)
        wav_file.writeframes(b"\x00" * sample_width * channels * 100)
    return buffer.getvalue()


def test_play_wav_bytes_plays_through_sounddevice(monkeypatch: pytest.MonkeyPatch) -> None:
    import sounddevice

    play_calls: list[dict[str, object]] = []
    monkeypatch.setattr(
        sounddevice,
        "play",
        lambda data, samplerate, device: play_calls.append(
            {"samplerate": samplerate, "device": device, "frames": len(data)}
        ),
    )
    monkeypatch.setattr(sounddevice, "wait", lambda: None)

    play_wav_bytes(_FIXTURE_WAV_BYTES)

    samplerate = play_calls[0]["samplerate"]
    assert isinstance(samplerate, int)
    assert len(play_calls) == 1
    assert samplerate > 0
    assert play_calls[0]["device"] is None


def test_play_wav_bytes_resolves_a_numeric_device_string(monkeypatch: pytest.MonkeyPatch) -> None:
    import sounddevice

    play_calls: list[object] = []
    monkeypatch.setattr(
        sounddevice, "play", lambda data, samplerate, device: play_calls.append(device)
    )
    monkeypatch.setattr(sounddevice, "wait", lambda: None)

    play_wav_bytes(_FIXTURE_WAV_BYTES, device="3")

    assert play_calls == [3]

    monkeypatch.setattr(
        sounddevice, "play", lambda data, samplerate, device: play_calls.append(device)
    )
    play_wav_bytes(_FIXTURE_WAV_BYTES, device="My Speaker")

    assert play_calls[-1] == "My Speaker"


def test_play_wav_bytes_rejects_an_unsupported_sample_width() -> None:
    wav_bytes = _make_wav_bytes(sample_width=1)

    with pytest.raises(AudioOutputUnavailable, match="sample width"):
        play_wav_bytes(wav_bytes)


def test_play_wav_bytes_wraps_a_playback_failure(monkeypatch: pytest.MonkeyPatch) -> None:
    import sounddevice

    def _raise(*args: object, **kwargs: object) -> None:
        raise RuntimeError("no such device")

    monkeypatch.setattr(sounddevice, "play", _raise)

    with pytest.raises(AudioOutputUnavailable, match="could not play audio"):
        play_wav_bytes(_FIXTURE_WAV_BYTES)


def test_missing_dependency_degrades_to_audio_output_unavailable(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import builtins

    real_import = builtins.__import__

    def _fake_import(name: str, *args: object, **kwargs: object) -> object:
        if name in ("sounddevice", "numpy"):
            raise ImportError(f"No module named '{name}'")
        return real_import(name, *args, **kwargs)  # type: ignore[arg-type]

    monkeypatch.setattr(builtins, "__import__", _fake_import)

    with pytest.raises(AudioOutputUnavailable, match="not installed"):
        play_wav_bytes(_FIXTURE_WAV_BYTES)
