"""Domain types for `052_Cloud_Voice_Endpoints`' capability-negotiation
message contract (`052b`, documented in
`docs/architecture/04_API_GUIDELINES.md`) and the per-connection
`VoiceSessionManager` that consumes them (`052d`,
`app/core/voice/session_manager.py`).

Deliberately not DB-backed — a voice session negotiation is per-connection
and ephemeral, living exactly as long as its WebSocket does. Same
"deliberately not persisted" precedent `016_Session_Memory`'s own
`SessionMemoryService` already established for a different kind of
short-lived conversational state (see that feature's "Persistence
decision")."""

from dataclasses import dataclass
from typing import Literal

SessionMode = Literal["broadcast", "private"]


@dataclass(frozen=True)
class CapabilityReport:
    """Client -> server, sent once immediately after connecting in
    capability-negotiation mode. Field meanings match
    `docs/architecture/04_API_GUIDELINES.md`'s own spec exactly — see that
    doc for why `shared_array_buffer` is informational rather than a hard
    requirement gate."""

    audio_worklet: bool
    wasm_simd: bool
    shared_array_buffer: bool
    media_recorder: bool
    opus: bool
    wants_private: bool

    @classmethod
    def from_message(cls, data: dict[str, object]) -> "CapabilityReport":
        # Defensive `.get(..., False)` rather than requiring every field:
        # this is the boundary where an untrusted client message is parsed,
        # and a client omitting a field it doesn't support should read as
        # "unsupported" (False), not raise — the server never *requires*
        # any of these (see the API guidelines' own note on
        # shared_array_buffer for the same reasoning applied app-wide).
        return cls(
            audio_worklet=bool(data.get("audio_worklet", False)),
            wasm_simd=bool(data.get("wasm_simd", False)),
            shared_array_buffer=bool(data.get("shared_array_buffer", False)),
            media_recorder=bool(data.get("media_recorder", False)),
            opus=bool(data.get("opus", False)),
            wants_private=bool(data.get("wants_private", False)),
        )


@dataclass(frozen=True)
class AudioFormat:
    sample_rate_hz: int
    encoding: str


@dataclass(frozen=True)
class SessionConfig:
    """Server -> client, sent once in reply to a `CapabilityReport`."""

    mode: SessionMode
    stt_provider: str
    audio_format: AudioFormat

    def to_dict(self) -> dict[str, object]:
        return {
            "v": 1,
            "type": "session_config",
            "mode": self.mode,
            "stt_provider": self.stt_provider,
            "audio_format": {
                "sample_rate_hz": self.audio_format.sample_rate_hz,
                "encoding": self.audio_format.encoding,
            },
        }
