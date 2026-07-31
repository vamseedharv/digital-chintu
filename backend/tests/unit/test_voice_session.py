"""`app/domain/voice_session.py` tests (`052_Cloud_Voice_Endpoints`, `052d`)
— `CapabilityReport.from_message`'s parsing/defaulting and
`SessionConfig.to_dict`'s wire shape, matching
`docs/architecture/04_API_GUIDELINES.md`'s documented `052b` message
contract exactly."""

from app.domain.voice_session import AudioFormat, CapabilityReport, SessionConfig


def test_from_message_parses_every_field() -> None:
    report = CapabilityReport.from_message(
        {
            "v": 1,
            "type": "capability_report",
            "audio_worklet": True,
            "wasm_simd": True,
            "shared_array_buffer": False,
            "media_recorder": True,
            "opus": True,
            "wants_private": True,
        }
    )

    assert report == CapabilityReport(
        audio_worklet=True,
        wasm_simd=True,
        shared_array_buffer=False,
        media_recorder=True,
        opus=True,
        wants_private=True,
    )


def test_from_message_defaults_missing_fields_to_false() -> None:
    report = CapabilityReport.from_message({"v": 1, "type": "capability_report"})

    assert report == CapabilityReport(
        audio_worklet=False,
        wasm_simd=False,
        shared_array_buffer=False,
        media_recorder=False,
        opus=False,
        wants_private=False,
    )


def test_session_config_to_dict_matches_the_documented_wire_shape() -> None:
    config = SessionConfig(
        mode="broadcast",
        stt_provider="whisper_cpp",
        audio_format=AudioFormat(sample_rate_hz=16000, encoding="pcm16"),
    )

    assert config.to_dict() == {
        "v": 1,
        "type": "session_config",
        "mode": "broadcast",
        "stt_provider": "whisper_cpp",
        "audio_format": {"sample_rate_hz": 16000, "encoding": "pcm16"},
    }
