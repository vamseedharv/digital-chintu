"""resample_pcm16 is pure stdlib (`array`) — testable without sounddevice,
numpy, or a real microphone. MicrophoneAudioSource's own construction/
capture is exercised only via its real, genuine absence in this venv (see
test_voice_runtime.py's fail-soft test), the same pattern engine.py/
stt_engine.py/tts_engine.py use for their own real-dependency-only code."""

import struct

import pytest

from app.core.voice.audio import SAMPLE_RATE_HZ, resample_pcm16


def _pcm16(*samples: int) -> bytes:
    return struct.pack(f"<{len(samples)}h", *samples)


def test_no_resampling_needed_returns_the_same_bytes() -> None:
    pcm = _pcm16(100, -200, 300, -400)

    result = resample_pcm16(pcm, from_rate=SAMPLE_RATE_HZ, out_samples=4)

    assert result == pcm


def test_downsamples_to_the_exact_requested_sample_count() -> None:
    # 48kHz -> 16kHz is the common "native mic rate" case found on real
    # Windows hardware in practice (see docs/features/011_Wake_Word.md).
    pcm = _pcm16(*range(0, 4800, 100))  # 48 samples

    result = resample_pcm16(pcm, from_rate=48_000, out_samples=16)

    assert len(result) == 16 * 2  # 16-bit samples


def test_upsamples_to_the_exact_requested_sample_count() -> None:
    pcm = _pcm16(0, 1000, 2000, 3000)

    result = resample_pcm16(pcm, from_rate=8_000, out_samples=8)

    assert len(result) == 8 * 2


@pytest.mark.parametrize("from_rate", [44_100, 22_050, 11_025])
def test_exact_output_length_holds_even_for_rates_that_do_not_divide_evenly(
    from_rate: int,
) -> None:
    # round(from_rate * 80 / 1000) samples, mirroring what
    # MicrophoneAudioSource actually captures per 80ms block.
    input_samples = round(from_rate * 80 / 1_000)
    pcm = _pcm16(*([0] * input_samples))

    result = resample_pcm16(pcm, from_rate=from_rate, out_samples=1280)

    assert len(result) == 1280 * 2


def test_empty_input_produces_silence_at_the_requested_length() -> None:
    result = resample_pcm16(b"", from_rate=48_000, out_samples=10)

    assert result == b"\x00\x00" * 10


def test_a_constant_signal_resamples_to_approximately_the_same_value() -> None:
    pcm = _pcm16(*([5000] * 48))

    result = resample_pcm16(pcm, from_rate=48_000, out_samples=16)

    values = struct.unpack(f"<{16}h", result)
    assert all(4900 <= v <= 5000 for v in values)
