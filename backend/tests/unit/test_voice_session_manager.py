"""`VoiceSessionManager` tests (`052_Cloud_Voice_Endpoints`, `052d`+`052e`).
Uses a bare fake implementing only `SpeechProvider`'s one method — no
subclassing — same conformance-testing style `test_stt_runtime.py`'s own
`_MinimalSpeechProvider` already established for `052a`."""

import pytest

from app.core.voice.session_manager import VoiceSessionManager
from app.domain.voice_session import CapabilityReport


class _FakeSpeechProvider:
    def __init__(self, text: str = "turn on the lights") -> None:
        self.text = text
        self.calls: list[bytes] = []

    def transcribe(self, pcm: bytes) -> str:
        self.calls.append(pcm)
        return self.text


def _report(*, wants_private: bool = False) -> CapabilityReport:
    return CapabilityReport(
        audio_worklet=True,
        wasm_simd=True,
        shared_array_buffer=False,
        media_recorder=True,
        opus=True,
        wants_private=wants_private,
    )


def test_mode_is_none_before_negotiation() -> None:
    manager = VoiceSessionManager(speech_provider=_FakeSpeechProvider())

    assert manager.mode is None


def test_negotiate_grants_private_when_wanted_and_authenticated() -> None:
    manager = VoiceSessionManager(speech_provider=_FakeSpeechProvider())

    config = manager.negotiate(_report(wants_private=True), authenticated_user_id=7)

    assert config.mode == "private"
    assert manager.mode == "private"


def test_negotiate_falls_back_to_broadcast_when_wanted_but_unauthenticated() -> None:
    manager = VoiceSessionManager(speech_provider=_FakeSpeechProvider())

    config = manager.negotiate(_report(wants_private=True), authenticated_user_id=None)

    assert config.mode == "broadcast"
    assert manager.mode == "broadcast"


def test_negotiate_stays_broadcast_when_not_wanted_even_if_authenticated() -> None:
    manager = VoiceSessionManager(speech_provider=_FakeSpeechProvider())

    config = manager.negotiate(_report(wants_private=False), authenticated_user_id=7)

    assert config.mode == "broadcast"


def test_negotiate_returns_the_configured_stt_provider_and_fixed_audio_format() -> None:
    manager = VoiceSessionManager(
        speech_provider=_FakeSpeechProvider(), stt_provider_name="azure_speech"
    )

    config = manager.negotiate(_report(), authenticated_user_id=None)

    assert config.stt_provider == "azure_speech"
    assert config.audio_format.sample_rate_hz == 16000
    assert config.audio_format.encoding == "pcm16"


@pytest.mark.asyncio
async def test_transcribe_delegates_to_the_injected_speech_provider() -> None:
    provider = _FakeSpeechProvider(text="turn off the lights")
    manager = VoiceSessionManager(speech_provider=provider)

    text = await manager.transcribe(b"\x00\x01\x02\x03")

    assert text == "turn off the lights"
    assert provider.calls == [b"\x00\x01\x02\x03"]


@pytest.mark.asyncio
async def test_transcribe_raises_when_no_speech_provider_was_configured() -> None:
    manager = VoiceSessionManager(speech_provider=None)

    with pytest.raises(RuntimeError):
        await manager.transcribe(b"\x00\x01")


@pytest.mark.asyncio
async def test_transcribe_never_publishes_a_transcription_event() -> None:
    # Design Decision 3: VoiceSessionManager must stay physically separate
    # from ConversationRuntime's global buses.
    from app.core.voice.stt_events import TranscriptionEvent, transcription_events

    manager = VoiceSessionManager(speech_provider=_FakeSpeechProvider())
    received: list[TranscriptionEvent] = []

    async def listener(event: TranscriptionEvent) -> None:
        received.append(event)

    transcription_events.subscribe(listener)
    try:
        await manager.transcribe(b"\x00\x01")
    finally:
        transcription_events.unsubscribe(listener)

    assert received == []
