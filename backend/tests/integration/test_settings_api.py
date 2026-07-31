import pytest
from fastapi.testclient import TestClient

# The reconciled default layout (030_Dynamic_UI) — every known widget, in
# its original fixed order, all visible — what GET /api/v1/settings
# returns for `dashboard_layout` whenever nothing has been saved yet.
# Mirrors app/domain/dashboard_layout.py's DASHBOARD_WIDGET_IDS order.
_DEFAULT_DASHBOARD_LAYOUT = [
    {"id": "health", "visible": True},
    {"id": "search", "visible": True},
    {"id": "weather", "visible": True},
    {"id": "reminders", "visible": True},
    {"id": "alarms", "visible": True},
    {"id": "todo", "visible": True},
    {"id": "shopping", "visible": True},
    {"id": "notes", "visible": True},
    {"id": "calendar", "visible": True},
    {"id": "news", "visible": True},
    {"id": "spotify", "visible": True},
    {"id": "youtube", "visible": True},
    {"id": "now_playing", "visible": True},
    {"id": "quick_actions", "visible": True},
    {"id": "files", "visible": True},
    {"id": "home_assistant", "visible": True},
]


def test_get_settings_returns_env_defaults_when_nothing_is_overridden(client: TestClient) -> None:
    response = client.get("/api/v1/settings")

    assert response.status_code == 200
    body = response.json()
    assert body == {
        "app_name": "Chintu",
        "default_theme": "system",
        "onboarding_complete": False,
        "wake_word": "Hey Chintu",
        "wake_word_enabled": True,
        "stt_enabled": True,
        "tts_enabled": True,
        "tts_voice": "en_US-lessac-low",
        "wake_word_model": "hey_jarvis",
        "wake_word_sensitivity": 0.5,
        "stt_model": "tiny.en",
        "default_language": "en-US",
        "google_calendar_ics_url": None,
        "photo_frame_enabled": True,
        "weather_location": None,
        "news_feed_url": None,
        "homeassistant_base_url": None,
        "browser_wake_word_enabled": False,
        "dashboard_layout": _DEFAULT_DASHBOARD_LAYOUT,
    }


def test_patch_updates_app_name_and_returns_the_new_value(client: TestClient) -> None:
    response = client.patch("/api/v1/settings", json={"app_name": "Jarvis"})

    assert response.status_code == 200
    assert response.json() == {
        "app_name": "Jarvis",
        "default_theme": "system",
        "onboarding_complete": False,
        # Derived from app_name — see test_wake_word_tracks_app_name_renames.
        "wake_word": "Hey Jarvis",
        "wake_word_enabled": True,
        "stt_enabled": True,
        "tts_enabled": True,
        "tts_voice": "en_US-lessac-low",
        "wake_word_model": "hey_jarvis",
        "wake_word_sensitivity": 0.5,
        "stt_model": "tiny.en",
        "default_language": "en-US",
        "google_calendar_ics_url": None,
        "photo_frame_enabled": True,
        "weather_location": None,
        "news_feed_url": None,
        "homeassistant_base_url": None,
        "browser_wake_word_enabled": False,
        "dashboard_layout": _DEFAULT_DASHBOARD_LAYOUT,
    }


def test_patch_updates_default_theme_and_returns_the_new_value(client: TestClient) -> None:
    response = client.patch("/api/v1/settings", json={"default_theme": "dark"})

    assert response.status_code == 200
    assert response.json() == {
        "app_name": "Chintu",
        "default_theme": "dark",
        "onboarding_complete": False,
        "wake_word": "Hey Chintu",
        "wake_word_enabled": True,
        "stt_enabled": True,
        "tts_enabled": True,
        "tts_voice": "en_US-lessac-low",
        "wake_word_model": "hey_jarvis",
        "wake_word_sensitivity": 0.5,
        "stt_model": "tiny.en",
        "default_language": "en-US",
        "google_calendar_ics_url": None,
        "photo_frame_enabled": True,
        "weather_location": None,
        "news_feed_url": None,
        "homeassistant_base_url": None,
        "browser_wake_word_enabled": False,
        "dashboard_layout": _DEFAULT_DASHBOARD_LAYOUT,
    }


def test_a_persisted_update_is_reflected_on_a_later_get(client: TestClient) -> None:
    client.patch("/api/v1/settings", json={"app_name": "Jarvis"})

    response = client.get("/api/v1/settings")

    assert response.json()["app_name"] == "Jarvis"


def test_a_partial_update_leaves_the_other_field_unchanged(client: TestClient) -> None:
    client.patch("/api/v1/settings", json={"app_name": "Jarvis"})

    response = client.patch("/api/v1/settings", json={"default_theme": "dark"})

    assert response.json() == {
        "app_name": "Jarvis",
        "default_theme": "dark",
        "onboarding_complete": False,
        "wake_word": "Hey Jarvis",
        "wake_word_enabled": True,
        "stt_enabled": True,
        "tts_enabled": True,
        "tts_voice": "en_US-lessac-low",
        "wake_word_model": "hey_jarvis",
        "wake_word_sensitivity": 0.5,
        "stt_model": "tiny.en",
        "default_language": "en-US",
        "google_calendar_ics_url": None,
        "photo_frame_enabled": True,
        "weather_location": None,
        "news_feed_url": None,
        "homeassistant_base_url": None,
        "browser_wake_word_enabled": False,
        "dashboard_layout": _DEFAULT_DASHBOARD_LAYOUT,
    }


def test_an_empty_update_is_a_no_op(client: TestClient) -> None:
    response = client.patch("/api/v1/settings", json={})

    assert response.status_code == 200
    assert response.json() == {
        "app_name": "Chintu",
        "default_theme": "system",
        "onboarding_complete": False,
        "wake_word": "Hey Chintu",
        "wake_word_enabled": True,
        "stt_enabled": True,
        "tts_enabled": True,
        "tts_voice": "en_US-lessac-low",
        "wake_word_model": "hey_jarvis",
        "wake_word_sensitivity": 0.5,
        "stt_model": "tiny.en",
        "default_language": "en-US",
        "google_calendar_ics_url": None,
        "photo_frame_enabled": True,
        "weather_location": None,
        "news_feed_url": None,
        "homeassistant_base_url": None,
        "browser_wake_word_enabled": False,
        "dashboard_layout": _DEFAULT_DASHBOARD_LAYOUT,
    }


def test_patch_rejects_a_blank_app_name(client: TestClient) -> None:
    response = client.patch("/api/v1/settings", json={"app_name": "   "})

    assert response.status_code == 422


def test_patch_rejects_an_overly_long_app_name(client: TestClient) -> None:
    response = client.patch("/api/v1/settings", json={"app_name": "x" * 65})

    assert response.status_code == 422


def test_patch_rejects_an_unknown_theme(client: TestClient) -> None:
    response = client.patch("/api/v1/settings", json={"default_theme": "purple"})

    assert response.status_code == 422


def test_a_rejected_update_does_not_persist_anything(client: TestClient) -> None:
    client.patch("/api/v1/settings", json={"app_name": "   "})

    response = client.get("/api/v1/settings")

    assert response.json()["app_name"] == "Chintu"


def test_onboarding_complete_defaults_to_false(client: TestClient) -> None:
    response = client.get("/api/v1/settings")

    assert response.json()["onboarding_complete"] is False


def test_patch_can_mark_onboarding_complete(client: TestClient) -> None:
    response = client.patch("/api/v1/settings", json={"onboarding_complete": True})

    assert response.status_code == 200
    assert response.json()["onboarding_complete"] is True


def test_onboarding_complete_persists_across_requests(client: TestClient) -> None:
    client.patch("/api/v1/settings", json={"onboarding_complete": True})

    response = client.get("/api/v1/settings")

    assert response.json()["onboarding_complete"] is True


def test_onboarding_can_be_marked_incomplete_again(client: TestClient) -> None:
    # Not a one-time irreversible gate — re-running onboarding should be
    # able to flip it back, same as any other setting.
    client.patch("/api/v1/settings", json={"onboarding_complete": True})

    response = client.patch("/api/v1/settings", json={"onboarding_complete": False})

    assert response.json()["onboarding_complete"] is False


def test_skipping_onboarding_does_not_touch_app_name_or_theme(client: TestClient) -> None:
    client.patch("/api/v1/settings", json={"app_name": "Jarvis", "default_theme": "dark"})

    response = client.patch("/api/v1/settings", json={"onboarding_complete": True})

    assert response.json() == {
        "app_name": "Jarvis",
        "default_theme": "dark",
        "onboarding_complete": True,
        "wake_word": "Hey Jarvis",
        "wake_word_enabled": True,
        "stt_enabled": True,
        "tts_enabled": True,
        "tts_voice": "en_US-lessac-low",
        "wake_word_model": "hey_jarvis",
        "wake_word_sensitivity": 0.5,
        "stt_model": "tiny.en",
        "default_language": "en-US",
        "google_calendar_ics_url": None,
        "photo_frame_enabled": True,
        "weather_location": None,
        "news_feed_url": None,
        "homeassistant_base_url": None,
        "browser_wake_word_enabled": False,
        "dashboard_layout": _DEFAULT_DASHBOARD_LAYOUT,
    }


def test_health_reflects_an_overridden_app_name(client: TestClient) -> None:
    client.patch("/api/v1/settings", json={"app_name": "Jarvis"})

    response = client.get("/api/v1/health")

    assert response.json()["app_name"] == "Jarvis"


def test_config_reflects_an_overridden_app_name_and_theme(client: TestClient) -> None:
    client.patch("/api/v1/settings", json={"app_name": "Jarvis", "default_theme": "dark"})

    response = client.get("/api/v1/config")

    body = response.json()
    assert body["app_name"] == "Jarvis"
    assert body["default_theme"] == "dark"
    # wake_word tracks a renamed assistant too (011_Wake_Word).
    assert body["wake_word"] == "Hey Jarvis"
    assert body["default_language"] == "en-US"


def test_config_reflects_an_overridden_default_language(client: TestClient) -> None:
    # default_language became DB-overridable in 031_Voice_Settings — /config
    # must reflect that override too, not just the env default.
    client.patch("/api/v1/settings", json={"default_language": "hi-IN"})

    response = client.get("/api/v1/config")

    assert response.json()["default_language"] == "hi-IN"


def test_wake_word_tracks_app_name_renames(client: TestClient) -> None:
    client.patch("/api/v1/settings", json={"app_name": "Jarvis"})

    response = client.get("/api/v1/settings")

    assert response.json()["wake_word"] == "Hey Jarvis"


def test_wake_word_enabled_defaults_to_true(client: TestClient) -> None:
    response = client.get("/api/v1/settings")

    assert response.json()["wake_word_enabled"] is True


def test_patch_can_disable_wake_word(client: TestClient) -> None:
    response = client.patch("/api/v1/settings", json={"wake_word_enabled": False})

    assert response.status_code == 200
    assert response.json()["wake_word_enabled"] is False


def test_wake_word_enabled_persists_across_requests(client: TestClient) -> None:
    client.patch("/api/v1/settings", json={"wake_word_enabled": False})

    response = client.get("/api/v1/settings")

    assert response.json()["wake_word_enabled"] is False


def test_stt_enabled_defaults_to_true(client: TestClient) -> None:
    response = client.get("/api/v1/settings")

    assert response.json()["stt_enabled"] is True


def test_patch_can_disable_stt(client: TestClient) -> None:
    response = client.patch("/api/v1/settings", json={"stt_enabled": False})

    assert response.status_code == 200
    assert response.json()["stt_enabled"] is False


def test_stt_enabled_persists_across_requests(client: TestClient) -> None:
    client.patch("/api/v1/settings", json={"stt_enabled": False})

    response = client.get("/api/v1/settings")

    assert response.json()["stt_enabled"] is False


def test_stt_enabled_and_wake_word_enabled_are_independent(client: TestClient) -> None:
    client.patch("/api/v1/settings", json={"stt_enabled": False})

    response = client.get("/api/v1/settings")

    assert response.json()["stt_enabled"] is False
    assert response.json()["wake_word_enabled"] is True


def test_tts_enabled_defaults_to_true(client: TestClient) -> None:
    response = client.get("/api/v1/settings")

    assert response.json()["tts_enabled"] is True


def test_patch_can_disable_tts(client: TestClient) -> None:
    response = client.patch("/api/v1/settings", json={"tts_enabled": False})

    assert response.status_code == 200
    assert response.json()["tts_enabled"] is False


def test_tts_enabled_persists_across_requests(client: TestClient) -> None:
    client.patch("/api/v1/settings", json={"tts_enabled": False})

    response = client.get("/api/v1/settings")

    assert response.json()["tts_enabled"] is False


def test_tts_voice_defaults_to_the_env_configured_voice(client: TestClient) -> None:
    response = client.get("/api/v1/settings")

    assert response.json()["tts_voice"] == "en_US-lessac-low"


def test_patch_can_change_tts_voice(client: TestClient) -> None:
    response = client.patch("/api/v1/settings", json={"tts_voice": "en_US-amy-medium"})

    assert response.status_code == 200
    assert response.json()["tts_voice"] == "en_US-amy-medium"


def test_tts_voice_persists_across_requests(client: TestClient) -> None:
    client.patch("/api/v1/settings", json={"tts_voice": "en_US-amy-medium"})

    response = client.get("/api/v1/settings")

    assert response.json()["tts_voice"] == "en_US-amy-medium"


def test_patch_rejects_a_blank_tts_voice(client: TestClient) -> None:
    response = client.patch("/api/v1/settings", json={"tts_voice": "   "})

    assert response.status_code == 422


def test_tts_enabled_and_wake_word_enabled_are_independent(client: TestClient) -> None:
    client.patch("/api/v1/settings", json={"tts_enabled": False})

    response = client.get("/api/v1/settings")

    assert response.json()["tts_enabled"] is False
    assert response.json()["wake_word_enabled"] is True
    assert response.json()["stt_enabled"] is True


def test_wake_word_model_defaults_to_the_env_configured_model(client: TestClient) -> None:
    response = client.get("/api/v1/settings")

    assert response.json()["wake_word_model"] == "hey_jarvis"


def test_patch_can_change_wake_word_model(client: TestClient) -> None:
    response = client.patch("/api/v1/settings", json={"wake_word_model": "alexa"})

    assert response.status_code == 200
    assert response.json()["wake_word_model"] == "alexa"


def test_wake_word_model_persists_across_requests(client: TestClient) -> None:
    client.patch("/api/v1/settings", json={"wake_word_model": "hey_mycroft"})

    response = client.get("/api/v1/settings")

    assert response.json()["wake_word_model"] == "hey_mycroft"


def test_patch_rejects_an_unknown_wake_word_model(client: TestClient) -> None:
    response = client.patch("/api/v1/settings", json={"wake_word_model": "hey_computer"})

    assert response.status_code == 422


def test_wake_word_sensitivity_defaults_to_the_env_configured_value(client: TestClient) -> None:
    response = client.get("/api/v1/settings")

    assert response.json()["wake_word_sensitivity"] == 0.5


def test_patch_can_change_wake_word_sensitivity(client: TestClient) -> None:
    response = client.patch("/api/v1/settings", json={"wake_word_sensitivity": 0.8})

    assert response.status_code == 200
    assert response.json()["wake_word_sensitivity"] == 0.8


def test_wake_word_sensitivity_persists_across_requests(client: TestClient) -> None:
    client.patch("/api/v1/settings", json={"wake_word_sensitivity": 0.9})

    response = client.get("/api/v1/settings")

    assert response.json()["wake_word_sensitivity"] == 0.9


@pytest.mark.parametrize("sensitivity", [-0.1, 1.1])
def test_patch_rejects_an_out_of_range_wake_word_sensitivity(
    client: TestClient, sensitivity: float
) -> None:
    response = client.patch("/api/v1/settings", json={"wake_word_sensitivity": sensitivity})

    assert response.status_code == 422


def test_stt_model_defaults_to_the_env_configured_model(client: TestClient) -> None:
    response = client.get("/api/v1/settings")

    assert response.json()["stt_model"] == "tiny.en"


def test_patch_can_change_stt_model(client: TestClient) -> None:
    response = client.patch("/api/v1/settings", json={"stt_model": "base"})

    assert response.status_code == 200
    assert response.json()["stt_model"] == "base"


def test_stt_model_persists_across_requests(client: TestClient) -> None:
    client.patch("/api/v1/settings", json={"stt_model": "small.en"})

    response = client.get("/api/v1/settings")

    assert response.json()["stt_model"] == "small.en"


def test_patch_rejects_an_unknown_stt_model(client: TestClient) -> None:
    response = client.patch("/api/v1/settings", json={"stt_model": "medium"})

    assert response.status_code == 422


def test_default_language_defaults_to_the_env_configured_value(client: TestClient) -> None:
    response = client.get("/api/v1/settings")

    assert response.json()["default_language"] == "en-US"


def test_patch_can_change_default_language(client: TestClient) -> None:
    response = client.patch("/api/v1/settings", json={"default_language": "hi-IN"})

    assert response.status_code == 200
    assert response.json()["default_language"] == "hi-IN"


def test_default_language_persists_across_requests(client: TestClient) -> None:
    client.patch("/api/v1/settings", json={"default_language": "fr"})

    response = client.get("/api/v1/settings")

    assert response.json()["default_language"] == "fr"


def test_patch_rejects_a_malformed_default_language(client: TestClient) -> None:
    response = client.patch("/api/v1/settings", json={"default_language": "english"})

    assert response.status_code == 422


def test_google_calendar_ics_url_defaults_to_none(client: TestClient) -> None:
    response = client.get("/api/v1/settings")

    assert response.json()["google_calendar_ics_url"] is None


def test_patch_can_set_google_calendar_ics_url(client: TestClient) -> None:
    response = client.patch(
        "/api/v1/settings",
        json={"google_calendar_ics_url": "https://calendar.google.com/calendar/ical/secret.ics"},
    )

    assert response.status_code == 200
    assert (
        response.json()["google_calendar_ics_url"]
        == "https://calendar.google.com/calendar/ical/secret.ics"
    )


def test_google_calendar_ics_url_persists_across_requests(client: TestClient) -> None:
    client.patch(
        "/api/v1/settings", json={"google_calendar_ics_url": "https://example.com/cal.ics"}
    )

    response = client.get("/api/v1/settings")

    assert response.json()["google_calendar_ics_url"] == "https://example.com/cal.ics"


def test_patch_can_clear_google_calendar_ics_url_by_sending_null(client: TestClient) -> None:
    client.patch(
        "/api/v1/settings", json={"google_calendar_ics_url": "https://example.com/cal.ics"}
    )

    response = client.patch("/api/v1/settings", json={"google_calendar_ics_url": None})

    assert response.status_code == 200
    assert response.json()["google_calendar_ics_url"] is None


def test_omitting_google_calendar_ics_url_leaves_it_unchanged(client: TestClient) -> None:
    client.patch(
        "/api/v1/settings", json={"google_calendar_ics_url": "https://example.com/cal.ics"}
    )

    response = client.patch("/api/v1/settings", json={"app_name": "Jarvis"})

    assert response.json()["google_calendar_ics_url"] == "https://example.com/cal.ics"


def test_patch_rejects_a_blank_google_calendar_ics_url(client: TestClient) -> None:
    response = client.patch("/api/v1/settings", json={"google_calendar_ics_url": "   "})

    assert response.status_code == 422


def test_photo_frame_enabled_defaults_to_true(client: TestClient) -> None:
    response = client.get("/api/v1/settings")

    assert response.json()["photo_frame_enabled"] is True


def test_patch_can_disable_photo_frame(client: TestClient) -> None:
    response = client.patch("/api/v1/settings", json={"photo_frame_enabled": False})

    assert response.status_code == 200
    assert response.json()["photo_frame_enabled"] is False


def test_photo_frame_enabled_persists_across_requests(client: TestClient) -> None:
    client.patch("/api/v1/settings", json={"photo_frame_enabled": False})

    response = client.get("/api/v1/settings")

    assert response.json()["photo_frame_enabled"] is False


def test_browser_wake_word_enabled_defaults_to_false(client: TestClient) -> None:
    # Unlike wake_word_enabled/stt_enabled/tts_enabled/photo_frame_enabled
    # (all default True) — 051_Browser_Wake_Word is opt-in, since it uses
    # the *viewer's* microphone and downloads WASM+ONNX assets.
    response = client.get("/api/v1/settings")

    assert response.json()["browser_wake_word_enabled"] is False


def test_patch_can_enable_browser_wake_word(client: TestClient) -> None:
    response = client.patch("/api/v1/settings", json={"browser_wake_word_enabled": True})

    assert response.status_code == 200
    assert response.json()["browser_wake_word_enabled"] is True


def test_browser_wake_word_enabled_persists_across_requests(client: TestClient) -> None:
    client.patch("/api/v1/settings", json={"browser_wake_word_enabled": True})

    response = client.get("/api/v1/settings")

    assert response.json()["browser_wake_word_enabled"] is True


def test_weather_location_defaults_to_none(client: TestClient) -> None:
    response = client.get("/api/v1/settings")

    assert response.json()["weather_location"] is None


def test_patch_can_set_weather_location(client: TestClient) -> None:
    response = client.patch("/api/v1/settings", json={"weather_location": "London,GB"})

    assert response.status_code == 200
    assert response.json()["weather_location"] == "London,GB"


def test_weather_location_persists_across_requests(client: TestClient) -> None:
    client.patch("/api/v1/settings", json={"weather_location": "Paris,FR"})

    response = client.get("/api/v1/settings")

    assert response.json()["weather_location"] == "Paris,FR"


def test_patch_can_clear_weather_location_by_sending_null(client: TestClient) -> None:
    client.patch("/api/v1/settings", json={"weather_location": "London,GB"})

    response = client.patch("/api/v1/settings", json={"weather_location": None})

    assert response.status_code == 200
    assert response.json()["weather_location"] is None


def test_omitting_weather_location_leaves_it_unchanged(client: TestClient) -> None:
    client.patch("/api/v1/settings", json={"weather_location": "London,GB"})

    response = client.patch("/api/v1/settings", json={"app_name": "Jarvis"})

    assert response.json()["weather_location"] == "London,GB"


def test_patch_rejects_a_blank_weather_location(client: TestClient) -> None:
    response = client.patch("/api/v1/settings", json={"weather_location": "   "})

    assert response.status_code == 422


def test_homeassistant_base_url_defaults_to_none(client: TestClient) -> None:
    response = client.get("/api/v1/settings")

    assert response.json()["homeassistant_base_url"] is None


def test_patch_can_set_homeassistant_base_url(client: TestClient) -> None:
    response = client.patch(
        "/api/v1/settings", json={"homeassistant_base_url": "http://ha.local:8123"}
    )

    assert response.status_code == 200
    assert response.json()["homeassistant_base_url"] == "http://ha.local:8123"


def test_homeassistant_base_url_persists_across_requests(client: TestClient) -> None:
    client.patch("/api/v1/settings", json={"homeassistant_base_url": "http://ha.local:8123"})

    response = client.get("/api/v1/settings")

    assert response.json()["homeassistant_base_url"] == "http://ha.local:8123"


def test_patch_can_clear_homeassistant_base_url_by_sending_null(client: TestClient) -> None:
    client.patch("/api/v1/settings", json={"homeassistant_base_url": "http://ha.local:8123"})

    response = client.patch("/api/v1/settings", json={"homeassistant_base_url": None})

    assert response.status_code == 200
    assert response.json()["homeassistant_base_url"] is None


def test_omitting_homeassistant_base_url_leaves_it_unchanged(client: TestClient) -> None:
    client.patch("/api/v1/settings", json={"homeassistant_base_url": "http://ha.local:8123"})

    response = client.patch("/api/v1/settings", json={"app_name": "Jarvis"})

    assert response.json()["homeassistant_base_url"] == "http://ha.local:8123"


def test_patch_rejects_a_blank_homeassistant_base_url(client: TestClient) -> None:
    response = client.patch("/api/v1/settings", json={"homeassistant_base_url": "   "})

    assert response.status_code == 422


def test_news_feed_url_defaults_to_none(client: TestClient) -> None:
    response = client.get("/api/v1/settings")

    assert response.json()["news_feed_url"] is None


def test_patch_can_set_news_feed_url(client: TestClient) -> None:
    response = client.patch(
        "/api/v1/settings", json={"news_feed_url": "https://example.com/feed.xml"}
    )

    assert response.status_code == 200
    assert response.json()["news_feed_url"] == "https://example.com/feed.xml"


def test_news_feed_url_persists_across_requests(client: TestClient) -> None:
    client.patch("/api/v1/settings", json={"news_feed_url": "https://example.com/feed.xml"})

    response = client.get("/api/v1/settings")

    assert response.json()["news_feed_url"] == "https://example.com/feed.xml"


def test_patch_can_clear_news_feed_url_by_sending_null(client: TestClient) -> None:
    client.patch("/api/v1/settings", json={"news_feed_url": "https://example.com/feed.xml"})

    response = client.patch("/api/v1/settings", json={"news_feed_url": None})

    assert response.status_code == 200
    assert response.json()["news_feed_url"] is None


def test_omitting_news_feed_url_leaves_it_unchanged(client: TestClient) -> None:
    client.patch("/api/v1/settings", json={"news_feed_url": "https://example.com/feed.xml"})

    response = client.patch("/api/v1/settings", json={"app_name": "Jarvis"})

    assert response.json()["news_feed_url"] == "https://example.com/feed.xml"


def test_patch_rejects_a_blank_news_feed_url(client: TestClient) -> None:
    response = client.patch("/api/v1/settings", json={"news_feed_url": "   "})

    assert response.status_code == 422


def test_dashboard_layout_defaults_to_every_widget_visible_in_order(client: TestClient) -> None:
    response = client.get("/api/v1/settings")

    assert response.json()["dashboard_layout"] == _DEFAULT_DASHBOARD_LAYOUT


def test_patch_can_hide_a_widget(client: TestClient) -> None:
    layout = [
        {**item, "visible": False} if item["id"] == "weather" else item
        for item in _DEFAULT_DASHBOARD_LAYOUT
    ]

    response = client.patch("/api/v1/settings", json={"dashboard_layout": layout})

    assert response.status_code == 200
    assert response.json()["dashboard_layout"] == layout


def test_patch_can_reorder_widgets(client: TestClient) -> None:
    reordered = [{"id": "quick_actions", "visible": True}, {"id": "health", "visible": True}]

    response = client.patch("/api/v1/settings", json={"dashboard_layout": reordered})

    assert response.status_code == 200
    body_ids = [item["id"] for item in response.json()["dashboard_layout"]]
    assert body_ids[0] == "quick_actions"
    assert body_ids[1] == "health"


def test_dashboard_layout_persists_across_requests(client: TestClient) -> None:
    layout = [{"id": "weather", "visible": False}]
    client.patch("/api/v1/settings", json={"dashboard_layout": layout})

    response = client.get("/api/v1/settings")

    weather = next(
        item for item in response.json()["dashboard_layout"] if item["id"] == "weather"
    )
    assert weather["visible"] is False


def test_omitting_dashboard_layout_leaves_it_unchanged(client: TestClient) -> None:
    client.patch(
        "/api/v1/settings", json={"dashboard_layout": [{"id": "weather", "visible": False}]}
    )

    response = client.patch("/api/v1/settings", json={"app_name": "Jarvis"})

    weather = next(
        item for item in response.json()["dashboard_layout"] if item["id"] == "weather"
    )
    assert weather["visible"] is False


def test_a_partial_layout_is_completed_with_missing_widgets_marked_visible(
    client: TestClient,
) -> None:
    response = client.patch(
        "/api/v1/settings", json={"dashboard_layout": [{"id": "reminders", "visible": False}]}
    )

    assert response.status_code == 200
    layout = response.json()["dashboard_layout"]
    assert {item["id"] for item in layout} == {item["id"] for item in _DEFAULT_DASHBOARD_LAYOUT}
    reminders = next(item for item in layout if item["id"] == "reminders")
    assert reminders["visible"] is False


def test_sending_dashboard_layout_as_null_leaves_it_unchanged(client: TestClient) -> None:
    client.patch(
        "/api/v1/settings", json={"dashboard_layout": [{"id": "weather", "visible": False}]}
    )

    response = client.patch("/api/v1/settings", json={"dashboard_layout": None})

    weather = next(
        item for item in response.json()["dashboard_layout"] if item["id"] == "weather"
    )
    assert weather["visible"] is False


def test_patch_rejects_an_unknown_dashboard_widget_id(client: TestClient) -> None:
    response = client.patch(
        "/api/v1/settings",
        json={"dashboard_layout": [{"id": "not-a-real-widget", "visible": True}]},
    )

    assert response.status_code == 422


def test_patch_rejects_a_duplicate_dashboard_widget_id(client: TestClient) -> None:
    response = client.patch(
        "/api/v1/settings",
        json={
            "dashboard_layout": [
                {"id": "reminders", "visible": True},
                {"id": "reminders", "visible": False},
            ]
        },
    )

    assert response.status_code == 422


def test_a_rejected_dashboard_layout_update_does_not_persist_anything(
    client: TestClient,
) -> None:
    client.patch(
        "/api/v1/settings",
        json={"dashboard_layout": [{"id": "not-a-real-widget", "visible": True}]},
    )

    response = client.get("/api/v1/settings")

    assert response.json()["dashboard_layout"] == _DEFAULT_DASHBOARD_LAYOUT


def test_openapi_schema_documents_the_settings_endpoint(client: TestClient) -> None:
    response = client.get("/openapi.json")

    assert response.status_code == 200
    paths = response.json()["paths"]
    assert "/api/v1/settings" in paths
    assert "get" in paths["/api/v1/settings"]
    assert "patch" in paths["/api/v1/settings"]
