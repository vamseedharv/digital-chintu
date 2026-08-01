"""`VoiceSessionManager` (`052_Cloud_Voice_Endpoints`, sub-feature `052d`,
wired up in `052e`/`052f`) — per-connection capability negotiation and
speech transcription, built on `052a`'s `SpeechProvider` Protocol and
`052b`'s capability-negotiation message contract
(`docs/architecture/04_API_GUIDELINES.md`).

**Wired into `/ws/conversation` as of `052e`/`052f`**
(`app/api/v1/endpoints/conversation.py`): one instance is constructed per
connection and its `negotiate()` is called if (and only if) that
connection sends a `capability_report` message — a connection that stays
silent gets exactly the pre-`052` behavior, per `052b`'s own documented
contract. Real private-mode grantability now depends on
`052e`'s WS session identity (`app/api/v1/deps.py`'s
`get_current_websocket_user`) — private is only ever negotiated for a
connection with a valid `chintu_user_session` cookie.

**Known, deliberate limitation — read before assuming "private" means
isolated**: this sub-feature wires up the *negotiation handshake* only.
`mode="private"` is negotiated and reported accurately, but no separate
private-audio-delivery channel exists yet — a session's actual wake-word/
transcript traffic still flows through the pre-existing global
`wake_word_events`/`transcription_events` buses → `ConversationRuntime`
broadcast, identically for every connection regardless of negotiated mode.
Building real per-session audio routing needs new message types this
epic's own approved Phase 1 plan never specified (only `capability_report`/
`session_config` were reviewed) — tracked as a follow-up in `BACKLOG.md`,
not silently unimplemented.

**Per-connection, not global** — unlike `ConversationRuntime` (one
process-wide singleton, subscribed to the shared event buses, broadcasting
to every connection), a `VoiceSessionManager` instance is constructed
fresh per WebSocket connection and holds only that connection's own
negotiated state. It **never** reads from or publishes to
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
        self,
        *,
        speech_provider: SpeechProvider | None = None,
        stt_provider_name: str = "whisper_cpp",
    ) -> None:
        # speech_provider is optional: /ws/conversation's own wiring
        # (052e/052f) only calls negotiate() today, never transcribe() —
        # see this module's own docstring on why real per-session audio
        # routing isn't built yet. transcribe() below still needs a real
        # provider to be usable at all, hence the explicit check there
        # rather than silently accepting None and failing deeper in a
        # asyncio.to_thread call.
        self._speech_provider = speech_provider
        self._stt_provider_name = stt_provider_name
        self._mode: SessionMode | None = None

    @property
    def mode(self) -> SessionMode | None:
        """`None` until `negotiate()` has run once for this connection."""
        return self._mode

    def negotiate(
        self, report: CapabilityReport, *, authenticated_user_id: int | None
    ) -> SessionConfig:
        """`authenticated_user_id` is whatever `052e`'s WS-handshake auth
        resolved for this connection (`None` if unauthenticated) — private
        mode is granted only when the client both wants it and the
        connection is actually authenticated. Falls back to broadcast
        rather than rejecting the connection when private isn't grantable,
        per `052b`'s own documented contract ("the server may still refuse
        ... never errors the connection closed just because private mode
        wasn't grantable")."""
        mode: SessionMode = (
            "private" if report.wants_private and authenticated_user_id is not None else "broadcast"
        )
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
        own docstring on why this stays physically separate from that bus.
        Raises `RuntimeError` if no `SpeechProvider` was injected — see
        `__init__`'s own comment on why that's expected today, not a bug."""
        if self._speech_provider is None:
            raise RuntimeError(
                "VoiceSessionManager.transcribe() requires a speech_provider; "
                "none was configured for this session"
            )
        return await asyncio.to_thread(self._speech_provider.transcribe, pcm)
