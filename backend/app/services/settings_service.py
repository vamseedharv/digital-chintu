"""Business logic for the settings subsystem: resolves the effective value
of each managed setting (a DB override if one exists, otherwise the
env-driven default) and validates new values before they're persisted.
"""

from app.core.config import SttModel, Theme, WakeWordModel, get_settings
from app.core.validation import validate_language_tag, validate_short_text
from app.domain.dashboard_layout import (
    DashboardWidgetLayoutItem,
    parse_dashboard_layout,
    serialize_dashboard_layout,
    validate_dashboard_layout,
)
from app.domain.settings import EffectiveSettings, SettingKey
from app.repositories.settings_repository import SettingsRepository


class SettingsService:
    def __init__(self, repository: SettingsRepository) -> None:
        self._repository = repository

    def get_effective_settings(self) -> EffectiveSettings:
        defaults = get_settings()
        overrides = self._repository.get_all()

        app_name = overrides.get(SettingKey.APP_NAME, defaults.app_name)
        theme_override = overrides.get(SettingKey.DEFAULT_THEME)
        default_theme = (
            Theme(theme_override) if theme_override is not None else defaults.default_theme
        )
        onboarding_override = overrides.get(SettingKey.ONBOARDING_COMPLETE)
        onboarding_complete = onboarding_override == "true"

        # No DB override of its own: an operator-pinned WAKE_WORD env var
        # wins if set, otherwise it's derived from the (possibly
        # DB-overridden) app_name — see docs/features/011_Wake_Word.md.
        wake_word = defaults.wake_word or f"Hey {app_name}"
        wake_word_enabled = self._bool_override(
            overrides, SettingKey.WAKE_WORD_ENABLED, default=True
        )
        stt_enabled = self._bool_override(overrides, SettingKey.STT_ENABLED, default=True)
        tts_enabled = self._bool_override(overrides, SettingKey.TTS_ENABLED, default=True)
        tts_voice = overrides.get(SettingKey.TTS_VOICE, defaults.tts_voice)

        wake_word_model_override = overrides.get(SettingKey.WAKE_WORD_MODEL)
        wake_word_model = (
            WakeWordModel(wake_word_model_override)
            if wake_word_model_override is not None
            else defaults.wake_word_model
        )
        wake_word_sensitivity = self._float_override(
            overrides, SettingKey.WAKE_WORD_SENSITIVITY, default=defaults.wake_word_sensitivity
        )
        stt_model_override = overrides.get(SettingKey.STT_MODEL)
        stt_model = (
            SttModel(stt_model_override) if stt_model_override is not None else defaults.stt_model
        )
        default_language = overrides.get(SettingKey.DEFAULT_LANGUAGE, defaults.default_language)
        google_calendar_ics_url = overrides.get(
            SettingKey.GOOGLE_CALENDAR_ICS_URL, defaults.google_calendar_ics_url
        )
        photo_frame_enabled = self._bool_override(
            overrides, SettingKey.PHOTO_FRAME_ENABLED, default=True
        )
        weather_location = overrides.get(SettingKey.WEATHER_LOCATION, defaults.weather_location)
        news_feed_url = overrides.get(SettingKey.NEWS_FEED_URL, defaults.news_feed_url)
        dashboard_layout = parse_dashboard_layout(overrides.get(SettingKey.DASHBOARD_LAYOUT))
        homeassistant_base_url = overrides.get(
            SettingKey.HOMEASSISTANT_BASE_URL, defaults.homeassistant_base_url
        )
        browser_wake_word_enabled = self._bool_override(
            overrides, SettingKey.BROWSER_WAKE_WORD_ENABLED, default=False
        )

        return EffectiveSettings(
            app_name=app_name,
            default_theme=default_theme,
            onboarding_complete=onboarding_complete,
            wake_word=wake_word,
            wake_word_enabled=wake_word_enabled,
            stt_enabled=stt_enabled,
            tts_enabled=tts_enabled,
            tts_voice=tts_voice,
            wake_word_model=wake_word_model,
            wake_word_sensitivity=wake_word_sensitivity,
            stt_model=stt_model,
            default_language=default_language,
            google_calendar_ics_url=google_calendar_ics_url,
            photo_frame_enabled=photo_frame_enabled,
            weather_location=weather_location,
            news_feed_url=news_feed_url,
            dashboard_layout=dashboard_layout,
            homeassistant_base_url=homeassistant_base_url,
            browser_wake_word_enabled=browser_wake_word_enabled,
        )

    @staticmethod
    def _bool_override(overrides: dict[str, str], key: SettingKey, *, default: bool) -> bool:
        override = overrides.get(key)
        return override == "true" if override is not None else default

    @staticmethod
    def _float_override(overrides: dict[str, str], key: SettingKey, *, default: float) -> float:
        override = overrides.get(key)
        return float(override) if override is not None else default

    def update_app_name(self, value: str) -> None:
        validated = validate_short_text(value, "app_name")
        self._repository.set(SettingKey.APP_NAME, validated)

    def update_default_theme(self, value: Theme) -> None:
        self._repository.set(SettingKey.DEFAULT_THEME, value.value)

    def update_onboarding_complete(self, value: bool) -> None:
        self._repository.set(SettingKey.ONBOARDING_COMPLETE, "true" if value else "false")

    def update_wake_word_enabled(self, value: bool) -> None:
        self._repository.set(SettingKey.WAKE_WORD_ENABLED, "true" if value else "false")

    def update_stt_enabled(self, value: bool) -> None:
        self._repository.set(SettingKey.STT_ENABLED, "true" if value else "false")

    def update_tts_enabled(self, value: bool) -> None:
        self._repository.set(SettingKey.TTS_ENABLED, "true" if value else "false")

    def update_tts_voice(self, value: str) -> None:
        validated = validate_short_text(value, "tts_voice")
        self._repository.set(SettingKey.TTS_VOICE, validated)

    def update_wake_word_model(self, value: WakeWordModel) -> None:
        self._repository.set(SettingKey.WAKE_WORD_MODEL, value.value)

    def update_wake_word_sensitivity(self, value: float) -> None:
        self._repository.set(SettingKey.WAKE_WORD_SENSITIVITY, str(value))

    def update_stt_model(self, value: SttModel) -> None:
        self._repository.set(SettingKey.STT_MODEL, value.value)

    def update_default_language(self, value: str) -> None:
        validated = validate_language_tag(value, "default_language")
        self._repository.set(SettingKey.DEFAULT_LANGUAGE, validated)

    def update_google_calendar_ics_url(self, value: str | None) -> None:
        """Unlike every other `update_*` here, `value=None` is a real,
        intentional action — "disconnect the calendar, fall back to
        disabled" — not "leave it unchanged" (the endpoint layer is
        responsible for only calling this when the field was genuinely
        provided in the request; see
        app/api/v1/endpoints/settings.py's `_google_calendar_ics_url_from_body`)."""
        if value is None:
            self._repository.delete(SettingKey.GOOGLE_CALENDAR_ICS_URL)
            return
        validated = validate_short_text(value, "google_calendar_ics_url", max_length=500)
        self._repository.set(SettingKey.GOOGLE_CALENDAR_ICS_URL, validated)

    def update_photo_frame_enabled(self, value: bool) -> None:
        self._repository.set(SettingKey.PHOTO_FRAME_ENABLED, "true" if value else "false")

    def update_weather_location(self, value: str | None) -> None:
        """Same clearable-to-`None` shape as `update_google_calendar_ics_url`
        above — see that method's own docstring."""
        if value is None:
            self._repository.delete(SettingKey.WEATHER_LOCATION)
            return
        validated = validate_short_text(value, "weather_location", max_length=200)
        self._repository.set(SettingKey.WEATHER_LOCATION, validated)

    def update_news_feed_url(self, value: str | None) -> None:
        """Same clearable-to-`None` shape as `update_google_calendar_ics_url`
        above — see that method's own docstring."""
        if value is None:
            self._repository.delete(SettingKey.NEWS_FEED_URL)
            return
        validated = validate_short_text(value, "news_feed_url", max_length=500)
        self._repository.set(SettingKey.NEWS_FEED_URL, validated)

    def update_homeassistant_base_url(self, value: str | None) -> None:
        """Same clearable-to-`None` shape as `update_google_calendar_ics_url`/
        `update_weather_location` above — see the first's own docstring."""
        if value is None:
            self._repository.delete(SettingKey.HOMEASSISTANT_BASE_URL)
            return
        validated = validate_short_text(value, "homeassistant_base_url", max_length=500)
        self._repository.set(SettingKey.HOMEASSISTANT_BASE_URL, validated)

    def update_browser_wake_word_enabled(self, value: bool) -> None:
        self._repository.set(SettingKey.BROWSER_WAKE_WORD_ENABLED, "true" if value else "false")

    def update_dashboard_layout(self, value: list[DashboardWidgetLayoutItem]) -> None:
        """Defense-in-depth re-validation (the API layer already validates
        the same rules on `SettingsUpdate.dashboard_layout` — see
        app/api/v1/endpoints/settings.py) so calling this service
        directly, bypassing the API, still can't persist an unknown or
        duplicated widget id. Deliberately not clearable to `None` like
        `google_calendar_ics_url`/`weather_location`/`news_feed_url`
        above — there's no "disabled" state for a layout, only "reset to
        default," which a caller achieves by submitting
        `default_dashboard_layout()` itself, not a special sentinel."""
        validated = validate_dashboard_layout(value)
        self._repository.set(SettingKey.DASHBOARD_LAYOUT, serialize_dashboard_layout(validated))
