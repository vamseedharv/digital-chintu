"""Audio playback abstraction — the output-side counterpart to audio.py's
microphone capture. Lazily imports `sounddevice`/`numpy` (the same
optional `voice` extra both already belong to, see backend/pyproject.toml)
so importing this module never fails on a machine without them installed
or without a working output device — same fail-soft shape as
`MicrophoneAudioSource`. Introduced by 018_Alarms, the first feature that
needs the backend to actually play sound rather than just return audio
bytes over HTTP for a browser to play (see
app/core/notifications/alarm_sink.py, its only caller so far)."""

import io
import wave


class AudioOutputUnavailable(Exception):
    """Raised when audio can't be played — missing dependency, no output
    device, an unsupported WAV format, or playback itself failing.
    Always caught by the caller (AlarmNotificationSink); must never crash
    the scheduler sweep that triggers it."""


def play_wav_bytes(wav_bytes: bytes, *, device: str = "") -> None:
    """Blocking — call via `asyncio.to_thread` from async code. Parses a
    complete WAV file's bytes (as `TtsRuntime.synthesize()` returns) and
    plays it through the system's default (or configured) output device,
    waiting for playback to finish before returning.

    `device` reuses the exact same numeric-string-vs-name resolution
    `MicrophoneAudioSource` uses for input devices (see audio.py) — the
    same VOICE_AUDIO_DEVICE setting/reasoning applies symmetrically to
    output, since a household device with one audio setup typically wants
    a single, consistent notion of "which device", input or output.
    """
    try:
        import numpy as np
        import sounddevice
    except ImportError as exc:
        raise AudioOutputUnavailable(
            "sounddevice/numpy are not installed — run `pip install '.[voice]'` "
            "to enable alarm audio playback"
        ) from exc

    with wave.open(io.BytesIO(wav_bytes), "rb") as wav_file:
        frame_count = wav_file.getnframes()
        channels = wav_file.getnchannels()
        sample_rate = wav_file.getframerate()
        sample_width = wav_file.getsampwidth()
        frames = wav_file.readframes(frame_count)

    if sample_width != 2:
        raise AudioOutputUnavailable(
            f"unsupported WAV sample width: {sample_width * 8}-bit (only 16-bit is supported)"
        )

    audio_array: np.ndarray = np.frombuffer(frames, dtype=np.int16)
    if channels > 1:
        audio_array = audio_array.reshape(-1, channels)

    resolved_device: int | str | None = int(device) if device.isdigit() else (device or None)
    try:
        sounddevice.play(audio_array, samplerate=sample_rate, device=resolved_device)
        sounddevice.wait()
    except Exception as exc:
        raise AudioOutputUnavailable(f"could not play audio: {exc}") from exc
