"""Orchestrates speech-to-text: subscribes to the wake-word event bus (no
changes to app/core/voice/runtime.py or events.py needed — that interface
is treated as stable, per docs/features/012_Speech_To_Text.md's
precondition), captures a short utterance via its own AudioSource instance
after each wake, transcribes it off the event loop, and publishes a
TranscriptionEvent for 015_Intent_Router to consume."""

import asyncio
import contextlib
import logging
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime

from app.core.voice.audio import AudioSource, AudioUnavailable, MicrophoneAudioSource
from app.core.voice.events import WakeWordEvent, WakeWordEventBus, wake_word_events
from app.core.voice.stt_engine import SpeechProvider, SttBusy, SttEngine, TranscriptionUnavailable
from app.core.voice.stt_events import (
    TranscriptionEvent,
    TranscriptionEventBus,
    transcription_events,
)

logger = logging.getLogger(__name__)

_FRAME_MS = 80


@dataclass(frozen=True)
class SttStatus:
    enabled: bool
    available: bool
    model: str | None
    reason: str | None
    last_transcription: str | None
    last_transcribed_at: datetime | None


def _whisper_language(bcp47_tag: str) -> str:
    """whisper.cpp only understands a bare ISO 639-1/639-2 code ("en",
    "hi") — `default_language` is stored as a full BCP-47-style tag
    ("en-US", "hi-IN") because that's also how it's validated/displayed
    elsewhere (see app/core/validation.py's `validate_language_tag`), so
    the region subtag is stripped only at this point of use."""
    return bcp47_tag.split("-")[0].lower()


class SttRuntime:
    """`engine`/`audio_source_factory` are injectable so tests can drive
    this with small fakes — no real pywhispercpp/sounddevice needed. When
    omitted, `start()` constructs the real engine (where an ImportError or
    model-load failure surfaces and is caught) and each capture opens a
    fresh real `MicrophoneAudioSource`.

    `engine` is typed as `SpeechProvider` (052_Cloud_Voice_Endpoints), not
    the concrete `SttEngine` — this runtime never depends on whisper.cpp
    specifics, only on the `transcribe(pcm) -> str` shape, so any future
    provider satisfying that shape (e.g. a cloud STT adapter) is injectable
    here without changes to this class.

    Construction takes no DB-dependent state (`stt_enabled` lives in the
    settings DB) — `enabled` is a parameter of `start()` instead, mirroring
    WakeWordRuntime exactly (see its docstring for why). `model_name` and
    `language` are *also* parameters of `start()`, not the constructor, for
    the same reason `WakeWordRuntime.start()` now takes `model_name`/
    `sensitivity`: both became genuinely DB-overridable settings in
    `031_Voice_Settings`."""

    def __init__(
        self,
        *,
        utterance_seconds: float,
        audio_device: str = "",
        wake_bus: WakeWordEventBus = wake_word_events,
        transcription_bus: TranscriptionEventBus = transcription_events,
        engine: SpeechProvider | None = None,
        audio_source_factory: Callable[[], AudioSource] | None = None,
    ) -> None:
        self._utterance_seconds = utterance_seconds
        self._audio_device = audio_device
        self._wake_bus = wake_bus
        self._transcription_bus = transcription_bus
        self._injected_engine = engine
        self._audio_source_factory = audio_source_factory or self._default_audio_source_factory

        self._model_name: str | None = None
        self._enabled = False
        self._available = False
        self._reason: str | None = "STT runtime has not started yet"
        self._engine: SpeechProvider | None = None
        self._capturing = False
        self._last_transcription: str | None = None
        self._last_transcribed_at: datetime | None = None
        self._tasks: set[asyncio.Task[None]] = set()

    def _default_audio_source_factory(self) -> AudioSource:
        return MicrophoneAudioSource(self._audio_device)

    @property
    def status(self) -> SttStatus:
        return SttStatus(
            enabled=self._enabled,
            available=self._available,
            model=self._model_name if self._available else None,
            reason=self._reason,
            last_transcription=self._last_transcription,
            last_transcribed_at=self._last_transcribed_at,
        )

    async def start(self, *, enabled: bool, model_name: str, language: str = "en-US") -> None:
        self._enabled = enabled
        self._model_name = model_name
        if not enabled:
            self._reason = "disabled via settings (stt_enabled=false)"
            logger.info("Speech-to-text is disabled via settings")
            return

        try:
            engine = self._injected_engine or SttEngine(
                model_name, language=_whisper_language(language)
            )
        except TranscriptionUnavailable as exc:
            self._reason = str(exc)
            logger.warning("Speech-to-text unavailable: %s", exc)
            return

        self._engine = engine
        self._available = True
        self._reason = None
        self._wake_bus.subscribe(self._on_wake)

    async def stop(self) -> None:
        if self._available:
            self._wake_bus.unsubscribe(self._on_wake)
            self._available = False
        self._engine = None

        tasks = list(self._tasks)
        for task in tasks:
            task.cancel()
        for task in tasks:
            with contextlib.suppress(asyncio.CancelledError):
                await task

    async def _on_wake(self, event: WakeWordEvent) -> None:
        # Fire-and-forget: must return immediately. WakeWordEventBus.publish()
        # awaits each listener in turn, so blocking here for the several
        # seconds a capture takes would stall the wake-word listen loop
        # itself and overflow its audio queue.
        #
        # _capturing is set here, synchronously, rather than at the top of
        # _capture_and_transcribe — that task body doesn't actually start
        # running until the next event-loop iteration, which left a window
        # where two wake events published back-to-back (no `await` between
        # them yielding control) could both see _capturing as False and both
        # start a capture.
        if event.trigger == "browser":
            # 051_Browser_Wake_Word: the browser detected this wake word
            # itself and will POST the utterance it captures directly to
            # POST /api/v1/stt/transcribe — opening a server-mic capture
            # here would be redundant at best (most browser-triggered
            # deployments have no server mic at all) and would race the
            # upload for the same `_capturing`/engine slot at worst.
            return
        if self._capturing:
            logger.info("Ignoring wake event — already capturing an utterance")
            return
        self._capturing = True
        task = asyncio.create_task(self._capture_and_transcribe(event))
        self._tasks.add(task)
        task.add_done_callback(self._tasks.discard)

    async def _capture_and_transcribe(self, wake_event: WakeWordEvent) -> None:
        try:
            audio_source = self._audio_source_factory()
            pcm = await self._capture_utterance(audio_source)
            await self._transcribe_and_publish(pcm, wake_event)
        except AudioUnavailable as exc:
            logger.warning("STT couldn't capture audio for an utterance: %s", exc)
        except Exception:
            logger.exception("STT failed to transcribe an utterance")
        finally:
            self._capturing = False

    async def transcribe_audio(self, pcm: bytes, wake_event: WakeWordEvent) -> str | None:
        """Transcribes browser-uploaded audio (051_Browser_Wake_Word) —
        the synchronous-HTTP counterpart to `_capture_and_transcribe`'s
        bus-driven server-mic path. Reuses the same `_capturing` mutex so a
        browser upload can never run concurrently with a server-mic
        capture (or another upload) against the single loaded `SttEngine`.
        Raises `TranscriptionUnavailable` if STT isn't available at all, or
        `SttBusy` if another capture/upload is already in flight — both are
        real synchronous responses to the caller, unlike `_on_wake`'s
        silent drop, since there's an actual HTTP client waiting."""
        if self._engine is None:
            raise TranscriptionUnavailable("STT is not available")
        if self._capturing:
            raise SttBusy("already capturing or transcribing an utterance")
        self._capturing = True
        try:
            return await self._transcribe_and_publish(pcm, wake_event)
        finally:
            self._capturing = False

    async def _transcribe_and_publish(self, pcm: bytes, wake_event: WakeWordEvent) -> str | None:
        engine = self._engine
        assert engine is not None  # only called while _engine is set
        text = await asyncio.to_thread(engine.transcribe, pcm)
        if not text:
            return None
        transcribed_at = datetime.now(UTC)
        self._last_transcription = text
        self._last_transcribed_at = transcribed_at
        await self._transcription_bus.publish(
            TranscriptionEvent(
                text=text, confidence=None, transcribed_at=transcribed_at, wake_event=wake_event
            )
        )
        return text

    async def _capture_utterance(self, audio_source: AudioSource) -> bytes:
        frame_count = max(1, round(self._utterance_seconds * 1000 / _FRAME_MS))
        frames: list[bytes] = []
        frame_source = audio_source.frames()
        try:
            async for frame in frame_source:
                frames.append(frame)
                if len(frames) >= frame_count:
                    break
        finally:
            aclose = getattr(frame_source, "aclose", None)
            if aclose is not None:
                await aclose()
        return b"".join(frames)
