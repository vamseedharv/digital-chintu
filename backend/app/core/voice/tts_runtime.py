"""Orchestrates text-to-speech: constructs the engine for the currently
configured voice at startup, or degrades gracefully if unavailable, and
exposes a plain `synthesize()` call — the "service interface any feature
can call with a string and get audio out" from
docs/features/013_Text_To_Speech.md. Unlike WakeWordRuntime/SttRuntime,
there's no event subscription here: TTS is request-driven, not
event-driven, so there's no background task or wake-bus dependency."""

import logging
from dataclasses import dataclass

from app.core.voice.tts_engine import TtsEngine, TtsUnavailable

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class TtsStatus:
    enabled: bool
    available: bool
    voice: str | None
    reason: str | None


class TtsRuntime:
    """`engine` is injectable so tests can drive this with a small fake —
    no real piper-tts needed. When omitted, `start()` constructs the real
    engine (where an ImportError/download/load failure surfaces and is
    caught).

    Construction takes no DB-dependent state — `models_dir` is env-only
    infra config, safe at `create_app()` time, but `voice` is a genuinely
    DB-overridable setting (`tts_voice`, unlike wake-word/STT's env-only
    model choices — see docs/features/013_Text_To_Speech.md), so it's a
    parameter of `start()` instead, resolved in `lifespan()` alongside
    `enabled` once dependency overrides are in place (same reasoning as
    WakeWordRuntime/SttRuntime — see their docstrings)."""

    def __init__(self, *, models_dir: str, engine: TtsEngine | None = None) -> None:
        self._models_dir = models_dir
        self._injected_engine = engine

        self._enabled = False
        self._available = False
        self._voice: str | None = None
        self._reason: str | None = "TTS runtime has not started yet"
        self._engine: TtsEngine | None = None

    @property
    def status(self) -> TtsStatus:
        return TtsStatus(
            enabled=self._enabled,
            available=self._available,
            voice=self._voice if self._available else None,
            reason=self._reason,
        )

    async def start(self, *, enabled: bool, voice: str) -> None:
        self._enabled = enabled
        if not enabled:
            self._reason = "disabled via settings (tts_enabled=false)"
            logger.info("Text-to-speech is disabled via settings")
            return

        try:
            engine = self._injected_engine or TtsEngine(voice, self._models_dir)
        except TtsUnavailable as exc:
            self._reason = str(exc)
            logger.warning("Text-to-speech unavailable: %s", exc)
            return

        self._engine = engine
        self._voice = voice
        self._available = True
        self._reason = None

    async def stop(self) -> None:
        self._engine = None
        self._available = False

    def synthesize(self, text: str) -> bytes:
        """Blocking — call via `asyncio.to_thread` from async code (e.g.
        the HTTP endpoint). Raises `TtsUnavailable` if TTS isn't currently
        available; any other exception (a genuine synthesis failure) is
        allowed to propagate — this is a per-call error, not a startup
        fail-soft case, and FastAPI turns it into a 500 without crashing
        the process."""
        if self._engine is None:
            raise TtsUnavailable(self._reason or "text-to-speech is not available")
        return self._engine.synthesize(text)
