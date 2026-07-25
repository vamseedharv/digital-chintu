"""An alarm-specific `NotificationSink` (018_Alarms): reuses the same
Protocol `LoggingNotificationSink` implements (per this feature's own
scope instruction — share the interface, don't duplicate it), but adds
"louder/different delivery" on top: always logs (the same honest
baseline every notification gets today, see logging_sink.py), and — if
013's TtsRuntime is available — additionally synthesizes a short spoken
announcement and plays it out loud via the new audio_output module.

Falls back to logging-only if TTS isn't enabled/available, or if audio
playback itself fails for any reason (missing sounddevice, no output
device, unsupported format, etc.) — never crashes the scheduler sweep
that calls it. See docs/features/018_Alarms.md's "Notification delivery"
section for the full rationale, including why this deliberately does NOT
also implement a synthetic beep/tone fallback: "audio via 013 TTS...if
available" describes TTS-produced sound specifically, not a mandate for
an unrelated tone-synthesis feature.
"""

import asyncio
import logging
from typing import Protocol

from app.core.voice.audio_output import AudioOutputUnavailable, play_wav_bytes
from app.core.voice.tts_engine import TtsUnavailable
from app.domain.notifications import Notification

logger = logging.getLogger(__name__)


class _TtsStatusLike(Protocol):
    available: bool


class SpeechSynthesizer(Protocol):
    """The subset of `app.core.voice.tts_runtime.TtsRuntime` this sink
    actually needs — a structural type (not the concrete class) so a
    test's fake TTS runtime satisfies it without inheriting from
    anything, the same reasoning `NotificationSink` itself is a Protocol.
    """

    @property
    def status(self) -> _TtsStatusLike: ...

    def synthesize(self, text: str) -> bytes: ...


class AlarmNotificationSink:
    """Implements `app.domain.notifications.NotificationSink`."""

    def __init__(self, *, tts_runtime: SpeechSynthesizer, audio_device: str = "") -> None:
        self._tts_runtime = tts_runtime
        self._audio_device = audio_device

    async def notify(self, notification: Notification) -> None:
        logger.info("Alarm: %s — %s", notification.title, notification.body)

        if not self._tts_runtime.status.available:
            return

        announcement = f"Alarm: {notification.title}" if notification.title else "Alarm"
        try:
            audio = await asyncio.to_thread(self._tts_runtime.synthesize, announcement)
            await asyncio.to_thread(play_wav_bytes, audio, device=self._audio_device)
        except (TtsUnavailable, AudioOutputUnavailable) as exc:
            logger.warning("Alarm audio playback unavailable, logged only: %s", exc)
        except Exception:
            logger.exception("Alarm audio playback failed unexpectedly, logged only")
