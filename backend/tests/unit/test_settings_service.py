import pytest
from sqlalchemy.orm import Session

from app.core.config import SttModel, Theme, WakeWordModel, get_settings
from app.domain.dashboard_layout import DASHBOARD_WIDGET_IDS, DashboardWidgetLayoutItem
from app.repositories.settings_repository import SettingsRepository
from app.services.settings_service import SettingsService


def _service(db_session: Session) -> SettingsService:
    return SettingsService(SettingsRepository(db_session))


def test_effective_settings_fall_back_to_env_defaults_when_nothing_is_overridden(
    db_session: Session,
) -> None:
    service = _service(db_session)
    defaults = get_settings()

    effective = service.get_effective_settings()

    assert effective.app_name == defaults.app_name
    assert effective.default_theme == defaults.default_theme
    assert effective.onboarding_complete is False


def test_update_app_name_is_reflected_in_effective_settings(db_session: Session) -> None:
    service = _service(db_session)

    service.update_app_name("Jarvis")

    assert service.get_effective_settings().app_name == "Jarvis"


def test_update_default_theme_is_reflected_in_effective_settings(db_session: Session) -> None:
    service = _service(db_session)

    service.update_default_theme(Theme.DARK)

    assert service.get_effective_settings().default_theme == Theme.DARK


def test_update_app_name_rejects_a_blank_value(db_session: Session) -> None:
    service = _service(db_session)

    with pytest.raises(ValueError, match="must not be blank"):
        service.update_app_name("   ")


def test_update_app_name_rejects_an_overly_long_value(db_session: Session) -> None:
    service = _service(db_session)

    with pytest.raises(ValueError, match="64 characters or fewer"):
        service.update_app_name("x" * 65)


def test_update_app_name_trims_surrounding_whitespace(db_session: Session) -> None:
    service = _service(db_session)

    service.update_app_name("  Jarvis  ")

    assert service.get_effective_settings().app_name == "Jarvis"


def test_only_the_updated_setting_changes(db_session: Session) -> None:
    service = _service(db_session)
    defaults = get_settings()

    service.update_app_name("Jarvis")

    effective = service.get_effective_settings()
    assert effective.app_name == "Jarvis"
    assert effective.default_theme == defaults.default_theme


def test_update_onboarding_complete_is_reflected_in_effective_settings(
    db_session: Session,
) -> None:
    service = _service(db_session)

    service.update_onboarding_complete(True)

    assert service.get_effective_settings().onboarding_complete is True


def test_onboarding_complete_can_be_flipped_back_to_false(db_session: Session) -> None:
    service = _service(db_session)
    service.update_onboarding_complete(True)

    service.update_onboarding_complete(False)

    assert service.get_effective_settings().onboarding_complete is False


def test_effective_settings_include_the_voice_pipeline_env_defaults(db_session: Session) -> None:
    service = _service(db_session)
    defaults = get_settings()

    effective = service.get_effective_settings()

    assert effective.wake_word_model == defaults.wake_word_model
    assert effective.wake_word_sensitivity == defaults.wake_word_sensitivity
    assert effective.stt_model == defaults.stt_model
    assert effective.default_language == defaults.default_language


def test_update_wake_word_model_is_reflected_in_effective_settings(db_session: Session) -> None:
    service = _service(db_session)

    service.update_wake_word_model(WakeWordModel.ALEXA)

    assert service.get_effective_settings().wake_word_model == WakeWordModel.ALEXA


def test_update_wake_word_sensitivity_is_reflected_in_effective_settings(
    db_session: Session,
) -> None:
    service = _service(db_session)

    service.update_wake_word_sensitivity(0.9)

    assert service.get_effective_settings().wake_word_sensitivity == 0.9


def test_update_stt_model_is_reflected_in_effective_settings(db_session: Session) -> None:
    service = _service(db_session)

    service.update_stt_model(SttModel.SMALL)

    assert service.get_effective_settings().stt_model == SttModel.SMALL


def test_update_default_language_is_reflected_in_effective_settings(db_session: Session) -> None:
    service = _service(db_session)

    service.update_default_language("hi-IN")

    assert service.get_effective_settings().default_language == "hi-IN"


def test_update_default_language_rejects_a_malformed_tag(db_session: Session) -> None:
    service = _service(db_session)

    with pytest.raises(ValueError, match="BCP-47-style tag"):
        service.update_default_language("english")


def test_effective_settings_default_google_calendar_ics_url_to_none(db_session: Session) -> None:
    service = _service(db_session)

    assert service.get_effective_settings().google_calendar_ics_url is None


def test_update_google_calendar_ics_url_is_reflected_in_effective_settings(
    db_session: Session,
) -> None:
    service = _service(db_session)

    service.update_google_calendar_ics_url("https://calendar.google.com/calendar/ical/secret.ics")

    assert (
        service.get_effective_settings().google_calendar_ics_url
        == "https://calendar.google.com/calendar/ical/secret.ics"
    )


def test_update_google_calendar_ics_url_can_be_cleared_back_to_none(db_session: Session) -> None:
    service = _service(db_session)
    service.update_google_calendar_ics_url("https://example.com/cal.ics")

    service.update_google_calendar_ics_url(None)

    assert service.get_effective_settings().google_calendar_ics_url is None


def test_update_google_calendar_ics_url_rejects_a_blank_value(db_session: Session) -> None:
    service = _service(db_session)

    with pytest.raises(ValueError, match="must not be blank"):
        service.update_google_calendar_ics_url("   ")


def test_update_google_calendar_ics_url_rejects_an_overly_long_value(db_session: Session) -> None:
    service = _service(db_session)

    with pytest.raises(ValueError, match="500 characters or fewer"):
        service.update_google_calendar_ics_url("https://example.com/" + "x" * 500)


def test_photo_frame_enabled_defaults_to_true(db_session: Session) -> None:
    service = _service(db_session)

    assert service.get_effective_settings().photo_frame_enabled is True


def test_update_photo_frame_enabled_is_reflected_in_effective_settings(
    db_session: Session,
) -> None:
    service = _service(db_session)

    service.update_photo_frame_enabled(False)

    assert service.get_effective_settings().photo_frame_enabled is False


def test_browser_wake_word_enabled_defaults_to_false(db_session: Session) -> None:
    # Unlike photo_frame_enabled above — 051_Browser_Wake_Word is opt-in.
    service = _service(db_session)

    assert service.get_effective_settings().browser_wake_word_enabled is False


def test_update_browser_wake_word_enabled_is_reflected_in_effective_settings(
    db_session: Session,
) -> None:
    service = _service(db_session)

    service.update_browser_wake_word_enabled(True)

    assert service.get_effective_settings().browser_wake_word_enabled is True


def test_effective_settings_default_weather_location_to_none(db_session: Session) -> None:
    service = _service(db_session)

    assert service.get_effective_settings().weather_location is None


def test_update_weather_location_is_reflected_in_effective_settings(db_session: Session) -> None:
    service = _service(db_session)

    service.update_weather_location("London,GB")

    assert service.get_effective_settings().weather_location == "London,GB"


def test_update_weather_location_can_be_cleared_back_to_none(db_session: Session) -> None:
    service = _service(db_session)
    service.update_weather_location("London,GB")

    service.update_weather_location(None)

    assert service.get_effective_settings().weather_location is None


def test_update_weather_location_rejects_a_blank_value(db_session: Session) -> None:
    service = _service(db_session)

    with pytest.raises(ValueError, match="must not be blank"):
        service.update_weather_location("   ")


def test_update_weather_location_rejects_an_overly_long_value(db_session: Session) -> None:
    service = _service(db_session)

    with pytest.raises(ValueError, match="200 characters or fewer"):
        service.update_weather_location("x" * 201)


def test_effective_settings_default_homeassistant_base_url_to_none(db_session: Session) -> None:
    service = _service(db_session)

    assert service.get_effective_settings().homeassistant_base_url is None


def test_update_homeassistant_base_url_is_reflected_in_effective_settings(
    db_session: Session,
) -> None:
    service = _service(db_session)

    service.update_homeassistant_base_url("http://ha.local:8123")

    assert service.get_effective_settings().homeassistant_base_url == "http://ha.local:8123"


def test_update_homeassistant_base_url_can_be_cleared_back_to_none(db_session: Session) -> None:
    service = _service(db_session)
    service.update_homeassistant_base_url("http://ha.local:8123")

    service.update_homeassistant_base_url(None)

    assert service.get_effective_settings().homeassistant_base_url is None


def test_update_homeassistant_base_url_rejects_a_blank_value(db_session: Session) -> None:
    service = _service(db_session)

    with pytest.raises(ValueError, match="must not be blank"):
        service.update_homeassistant_base_url("   ")


def test_update_homeassistant_base_url_rejects_an_overly_long_value(db_session: Session) -> None:
    service = _service(db_session)

    with pytest.raises(ValueError, match="500 characters or fewer"):
        service.update_homeassistant_base_url("x" * 501)


def test_effective_settings_default_news_feed_url_to_none(db_session: Session) -> None:
    service = _service(db_session)

    assert service.get_effective_settings().news_feed_url is None


def test_update_news_feed_url_is_reflected_in_effective_settings(db_session: Session) -> None:
    service = _service(db_session)

    service.update_news_feed_url("https://example.com/feed.xml")

    assert service.get_effective_settings().news_feed_url == "https://example.com/feed.xml"


def test_update_news_feed_url_can_be_cleared_back_to_none(db_session: Session) -> None:
    service = _service(db_session)
    service.update_news_feed_url("https://example.com/feed.xml")

    service.update_news_feed_url(None)

    assert service.get_effective_settings().news_feed_url is None


def test_update_news_feed_url_rejects_a_blank_value(db_session: Session) -> None:
    service = _service(db_session)

    with pytest.raises(ValueError, match="must not be blank"):
        service.update_news_feed_url("   ")


def test_update_news_feed_url_rejects_an_overly_long_value(db_session: Session) -> None:
    service = _service(db_session)

    with pytest.raises(ValueError, match="500 characters or fewer"):
        service.update_news_feed_url("https://example.com/" + "x" * 500)


def test_effective_settings_default_dashboard_layout_to_every_widget_visible_in_order(
    db_session: Session,
) -> None:
    service = _service(db_session)

    layout = service.get_effective_settings().dashboard_layout

    assert [item.widget_id for item in layout] == list(DASHBOARD_WIDGET_IDS)
    assert all(item.visible for item in layout)


def test_update_dashboard_layout_is_reflected_in_effective_settings(db_session: Session) -> None:
    service = _service(db_session)

    service.update_dashboard_layout(
        [
            DashboardWidgetLayoutItem(widget_id="weather", visible=False),
            DashboardWidgetLayoutItem(widget_id="reminders", visible=True),
        ]
    )

    layout = service.get_effective_settings().dashboard_layout
    weather = next(item for item in layout if item.widget_id == "weather")
    reminders = next(item for item in layout if item.widget_id == "reminders")
    assert weather.visible is False
    assert reminders.visible is True


def test_update_dashboard_layout_reorders_widgets(db_session: Session) -> None:
    service = _service(db_session)

    service.update_dashboard_layout(
        [
            DashboardWidgetLayoutItem(widget_id="quick_actions", visible=True),
            DashboardWidgetLayoutItem(widget_id="health", visible=True),
        ]
    )

    layout = service.get_effective_settings().dashboard_layout
    assert layout[0].widget_id == "quick_actions"
    assert layout[1].widget_id == "health"


def test_update_dashboard_layout_rejects_an_unknown_widget_id(db_session: Session) -> None:
    service = _service(db_session)

    with pytest.raises(ValueError, match="Unknown dashboard widget id"):
        service.update_dashboard_layout(
            [DashboardWidgetLayoutItem(widget_id="not-a-real-widget", visible=True)]
        )


def test_update_dashboard_layout_rejects_a_duplicate_widget_id(db_session: Session) -> None:
    service = _service(db_session)

    with pytest.raises(ValueError, match="Duplicate dashboard widget id"):
        service.update_dashboard_layout(
            [
                DashboardWidgetLayoutItem(widget_id="reminders", visible=True),
                DashboardWidgetLayoutItem(widget_id="reminders", visible=False),
            ]
        )


def test_a_rejected_dashboard_layout_update_does_not_persist_anything(
    db_session: Session,
) -> None:
    service = _service(db_session)

    with pytest.raises(ValueError):
        service.update_dashboard_layout(
            [DashboardWidgetLayoutItem(widget_id="not-a-real-widget", visible=True)]
        )

    layout = service.get_effective_settings().dashboard_layout
    assert [item.widget_id for item in layout] == list(DASHBOARD_WIDGET_IDS)
