"""Wraps Piper text-to-speech. Lazily imports `piper` (an optional `voice`
extra, see backend/pyproject.toml) so importing this module never fails on
a machine without it installed — see docs/features/013_Text_To_Speech.md.

Piper's actively-maintained package is GPL-3.0-or-later (the original MIT
rhasspy/piper is archived/unmaintained as of Oct 2025) — kept strictly
opt-in and never bundled/distributed by this repo; see
docs/architecture/07_DEPLOYMENT.md's "Text-to-Speech" section."""

import io
import subprocess
import sys
import wave
from pathlib import Path


class TtsUnavailable(Exception):
    """Raised when the TTS engine can't be constructed — library not
    installed, voice model couldn't be downloaded (e.g. no network on
    first use of a given voice) or loaded. Always caught one level up
    (TtsRuntime.start()); must never crash the backend."""


class TtsEngine:
    """Loads a single Piper voice and synthesizes text to WAV audio."""

    def __init__(self, voice: str, models_dir: str) -> None:
        try:
            from piper import PiperVoice
        except ImportError as exc:
            raise TtsUnavailable(
                "piper-tts is not installed — run `pip install '.[voice]'` "
                "to enable text-to-speech"
            ) from exc

        models_path = Path(models_dir)
        models_path.mkdir(parents=True, exist_ok=True)
        model_file = models_path / f"{voice}.onnx"

        if not model_file.exists():
            # Offline-first: this subprocess only runs the first time a
            # given voice is used. Once the .onnx file is cached here,
            # every later startup finds it and skips the network entirely.
            try:
                subprocess.run(
                    [
                        sys.executable,
                        "-m",
                        "piper.download_voices",
                        voice,
                        "--data-dir",
                        str(models_path),
                    ],
                    check=True,
                    capture_output=True,
                    text=True,
                    timeout=300,
                )
            except (subprocess.CalledProcessError, subprocess.TimeoutExpired, OSError) as exc:
                raise TtsUnavailable(
                    f"could not download voice '{voice}' (offline, or not a real "
                    f"voice name?): {exc}"
                ) from exc

        try:
            self._voice = PiperVoice.load(str(model_file))
        except Exception as exc:
            raise TtsUnavailable(f"could not load TTS voice '{voice}': {exc}") from exc

    def synthesize(self, text: str) -> bytes:
        """Blocking — run via `asyncio.to_thread` from async code. Returns
        a complete WAV file's bytes (not a stream — see
        docs/features/013_Text_To_Speech.md for why streaming, while
        possible with Piper's own chunked API, is deliberately out of
        scope for this pass).

        `synthesize_wav()` expects an already-opened `wave.Wave_write`
        object (it calls `setnchannels`/`setframerate`/etc. on whatever is
        passed in) — a bare `io.BytesIO()` doesn't have those methods.
        `wave.open()` on a file-like object never closes it itself (only
        a path string it opened would be), so the buffer is still readable
        via `getvalue()` after the `with` block flushes the WAV header."""
        buffer = io.BytesIO()
        with wave.open(buffer, "wb") as wav_file:
            self._voice.synthesize_wav(text, wav_file)
        return buffer.getvalue()
