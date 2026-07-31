"""`VoiceSessionManager` (`052_Cloud_Voice_Endpoints`, sub-feature `052d`) —
per-connection capability negotiation and speech transcription, built on
`052a`'s `SpeechProvider` Protocol and `052b`'s capability-negotiation
message contract (`docs/architecture/04_API_GUIDELINES.md`).

**Ships inert in `052d`**: nothing in this codebase constructs or reaches
this class from a real WebSocket endpoint yet — it exists as a fully
tested, standalone unit, the same way `052a`'s `SpeechProvider`/
`WakeWordProvider` Protocols shipped as a pure type boundary before
anything consumed them. Wiring a real endpoint to this requires `052e`
(authenticated WS session identity, needed before private mode can ever
actually be granted) and `052f` (a real client that sends a
`capability_report` message) — see the epic's own Migration Strategy for
why those are sequenced first. Until then this component is unreachable by
any production client, so its existence has zero user-facing effect and a
trivial rollback (delete the file).

**Per-connection, not global** — unlike `ConversationRuntime` (one
process-wide singleton, subscribed to the shared event buses, broadcasting
to every connection), a `VoiceSessionManager` instance is meant to be
constructed fresh per WebSocket connection and holds only that
connection's own negotiated state. It **never** reads from or publishes to
`wake_word_events`/`transcription_events` — Design Decision 3 in
`docs/features/052_Cloud_Voice_Endpoints.md` treats keeping this component
physically separate from `ConversationRuntime`'s global broadcast pipeline
as a hard requirement, not an implementation detail: forcing session
scoping onto an inherently global bus was identified as unnecessary
complexity to avoid."""

import asyncio

from app.core.voice.stt_engine import SpeechProvider
from app.domain.voice_session import AudioFormat, CapabilityReport, SessionConfig, SessionMode

_AUDIO_FORMAT = AudioFormat(sample_rate_hz=16000, encoding="pcm16")


class VoiceSessionManager:
    def __init__(
        self, *, speech_provider: SpeechProvider, stt_provider_name: str = "whisper_cpp"
    ) -> None:
        self._speech_provider = speech_provider
        self._stt_provider_name = stt_provider_name
        self._mode: SessionMode | None = None

    @property
    def mode(self) -> SessionMode | None:
        """`None` until `negotiate()` has run once for this connection."""
        return self._mode

    def negotiate(self, report: CapabilityReport) -> SessionConfig:
        # `report.wants_private` isn't consulted yet: 052e (WS session
        # identity) hasn't landed, so no authenticated user session can
        # ever be threaded into the handshake at this point in the epic —
        # private mode is therefore never grantable regardless of what the
        # client requests. Falls back to broadcast rather than rejecting
        # the connection, per 052b's own documented contract ("the server
        # may still refuse ... never errors the connection closed just
        # because private mode wasn't grantable").
        mode: SessionMode = "broadcast"
        self._mode = mode
        return SessionConfig(
            mode=mode, stt_provider=self._stt_provider_name, audio_format=_AUDIO_FORMAT
        )

    async def transcribe(self, pcm: bytes) -> str:
        """Delegates to the injected `SpeechProvider` — the same
        `asyncio.to_thread` contract `SttRuntime._transcribe_and_publish`
        already uses for the same reason (`SpeechProvider.transcribe` is
        blocking by design). Deliberately does not publish a
        `TranscriptionEvent` on `transcription_events` — see this module's
        own docstring on why this stays physically separate from that bus."""
        return await asyncio.to_thread(self._speech_provider.transcribe, pcm)
