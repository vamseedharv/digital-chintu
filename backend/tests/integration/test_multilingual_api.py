"""Integration coverage for 032_Multilingual: proves the Settings API can
configure the voice pipeline for a language other than English end-to-end,
and that both of this repo's two verified languages (English, Spanish) —
see docs/features/032_Multilingual.md — persist and are reflected
consistently across GET /api/v1/settings and GET /api/v1/config. Actual
transcription-language plumbing (SttRuntime -> SttEngine) is covered by
tests/unit/test_stt_runtime.py; this file is the API/Settings-integration
half of the same guarantee."""

from fastapi.testclient import TestClient


def test_settings_can_be_fully_reconfigured_for_spanish(client: TestClient) -> None:
    response = client.patch(
        "/api/v1/settings",
        json={
            "default_language": "es-ES",
            "stt_model": "small",
            "tts_voice": "es_ES-davefx-medium",
        },
    )

    assert response.status_code == 200
    body = response.json()
    assert body["default_language"] == "es-ES"
    assert body["stt_model"] == "small"
    assert body["tts_voice"] == "es_ES-davefx-medium"


def test_spanish_configuration_persists_across_requests(client: TestClient) -> None:
    client.patch(
        "/api/v1/settings",
        json={
            "default_language": "es-ES",
            "stt_model": "small",
            "tts_voice": "es_ES-davefx-medium",
        },
    )

    response = client.get("/api/v1/settings")

    body = response.json()
    assert body["default_language"] == "es-ES"
    assert body["stt_model"] == "small"
    assert body["tts_voice"] == "es_ES-davefx-medium"


def test_config_endpoint_reflects_the_spanish_override_too(client: TestClient) -> None:
    client.patch("/api/v1/settings", json={"default_language": "es-ES"})

    response = client.get("/api/v1/config")

    assert response.json()["default_language"] == "es-ES"


def test_switching_back_to_english_is_a_normal_update(client: TestClient) -> None:
    client.patch(
        "/api/v1/settings",
        json={
            "default_language": "es-ES",
            "stt_model": "small",
            "tts_voice": "es_ES-davefx-medium",
        },
    )

    response = client.patch(
        "/api/v1/settings",
        json={"default_language": "en-US", "stt_model": "tiny.en", "tts_voice": "en_US-lessac-low"},
    )

    body = response.json()
    assert body["default_language"] == "en-US"
    assert body["stt_model"] == "tiny.en"
    assert body["tts_voice"] == "en_US-lessac-low"


def test_multilingual_stt_model_is_independent_of_language(client: TestClient) -> None:
    # A multilingual model (no ".en" suffix) can be paired with any
    # language; an English-only model can still technically be selected
    # alongside a non-English default_language (the API doesn't cross-
    # validate the two — whisper.cpp itself would simply transcribe poorly,
    # which is a model-choice quality issue, not a validation error).
    response = client.patch(
        "/api/v1/settings", json={"default_language": "es-ES", "stt_model": "base"}
    )

    assert response.status_code == 200
    body = response.json()
    assert body["default_language"] == "es-ES"
    assert body["stt_model"] == "base"
