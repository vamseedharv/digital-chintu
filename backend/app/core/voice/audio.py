"""Audio capture abstraction. `MicrophoneAudioSource` lazily imports
`sounddevice` (an optional `voice` extra, see backend/pyproject.toml) so
importing this module never fails on a machine without it installed or
without a working input device — see docs/features/011_Wake_Word.md."""

import array
from collections.abc import AsyncIterator
from typing import Protocol

# openWakeWord expects 16-bit mono PCM at 16kHz, in multiples of 80ms
# (see https://github.com/dscripka/openWakeWord). 80ms @ 16kHz, 16-bit mono:
SAMPLE_RATE_HZ = 16_000
FRAME_MS = 80
FRAME_SAMPLES = SAMPLE_RATE_HZ * FRAME_MS // 1_000
FRAME_BYTES = FRAME_SAMPLES * 2  # 16-bit samples

# Many real hardware input devices (confirmed on Windows/WASAPI in
# practice, not just in theory) refuse to open at 16kHz directly, even
# though software/virtual devices often accept arbitrary rates — common
# native rates are tried in this order after 16kHz itself.
_FALLBACK_SAMPLE_RATES = (48_000, 44_100, 32_000, 22_050, 11_025, 8_000)


class AudioUnavailable(Exception):
    """Raised when no usable audio input exists — missing dependency, no
    input device, or the device failed to open. Always caught one level up
    (WakeWordRuntime.start()); must never crash the backend."""


class AudioSource(Protocol):
    def frames(self) -> AsyncIterator[bytes]:
        """Yield consecutive FRAME_BYTES-sized 16kHz mono PCM16 chunks."""
        ...


def resample_pcm16(pcm: bytes, *, from_rate: int, out_samples: int) -> bytes:
    """Resamples one captured block of 16-bit mono PCM to exactly
    `out_samples` samples via linear interpolation — a simple resampler,
    not a high-fidelity one, but sufficient input quality for wake-word/STT
    models that are themselves tolerant of moderate quality loss.

    Deliberately pure stdlib (`array`), not numpy: numpy is itself only a
    `voice`-extras dependency (see backend/pyproject.toml), and this
    function needs to stay testable — and usable — without any optional
    dependency installed, the same as `write_pcm16_wav` in stt_engine.py.

    Requesting an exact `out_samples` count (rather than computing a ratio
    and hoping it lands on FRAME_SAMPLES) sidesteps float-rounding
    variance between captured blocks — callers that need a fixed frame
    size (see engine.py's exact-length check) always get one.
    """
    if from_rate == SAMPLE_RATE_HZ:
        return pcm

    samples = array.array("h")
    samples.frombytes(pcm)
    src_len = len(samples)
    if src_len == 0 or out_samples <= 0:
        return b"\x00\x00" * out_samples

    out = array.array("h", bytes(2 * out_samples))
    # (src_len - 1) / (out_samples - 1): the last output sample lands
    # exactly on the last input sample, same convention as
    # numpy.linspace/numpy.interp would give for this mapping.
    scale = (src_len - 1) / (out_samples - 1) if out_samples > 1 else 0.0
    for i in range(out_samples):
        position = i * scale
        index = int(position)
        fraction = position - index
        if index + 1 < src_len:
            value = samples[index] * (1 - fraction) + samples[index + 1] * fraction
        else:
            value = samples[index]
        out[i] = max(-32768, min(32767, round(value)))
    return out.tobytes()


class MicrophoneAudioSource:
    """Captures from the system's default (or configured) input device via
    `sounddevice`. Construction raises `AudioUnavailable` if the `voice`
    extra isn't installed or no matching device exists — never at import
    time, only when actually instantiated.

    If the device doesn't support 16kHz directly, captures at whichever of
    `_FALLBACK_SAMPLE_RATES` it does support and resamples each block down
    to 16kHz before yielding — real hardware commonly only supports its
    own native rate (44.1kHz/48kHz), unlike software/virtual devices."""

    def __init__(self, device: str = "") -> None:
        try:
            import sounddevice  # noqa: F401
        except ImportError as exc:
            raise AudioUnavailable(
                "sounddevice is not installed — run `pip install '.[voice]'` "
                "to enable microphone capture"
            ) from exc

        self._sounddevice = sounddevice
        self._device = device or None
        self._capture_rate = self._resolve_capture_rate()

    def _resolve_capture_rate(self) -> int:
        for rate in (SAMPLE_RATE_HZ, *_FALLBACK_SAMPLE_RATES):
            try:
                # Raises sounddevice.PortAudioError (subclass of Exception)
                # if the device doesn't exist or can't open at this rate.
                self._sounddevice.check_input_settings(
                    device=self._device, samplerate=rate, channels=1, dtype="int16"
                )
                return rate
            except Exception:
                continue
        raise AudioUnavailable(
            "no usable audio input device: none of the tried sample rates "
            f"({SAMPLE_RATE_HZ}, {', '.join(str(r) for r in _FALLBACK_SAMPLE_RATES)}) "
            "were accepted"
        )

    async def frames(self) -> AsyncIterator[bytes]:
        import asyncio

        loop = asyncio.get_running_loop()
        queue: asyncio.Queue[bytes] = asyncio.Queue(maxsize=32)
        capture_blocksize = round(self._capture_rate * FRAME_MS / 1_000)

        def _callback(indata: object, frame_count: int, time_info: object, status: object) -> None:
            data = bytes(indata)  # type: ignore[call-overload]
            loop.call_soon_threadsafe(queue.put_nowait, data)

        stream = self._sounddevice.RawInputStream(
            samplerate=self._capture_rate,
            blocksize=capture_blocksize,
            device=self._device,
            channels=1,
            dtype="int16",
            callback=_callback,
        )
        with stream:
            while True:
                raw = await queue.get()
                yield resample_pcm16(
                    raw, from_rate=self._capture_rate, out_samples=FRAME_SAMPLES
                )
