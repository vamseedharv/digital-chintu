"""Domain-level concepts for per-profile settings overrides
(037_User_Profiles) — a second, narrower key/value layer sitting on top
of `app/domain/settings.py`'s own household-wide `EffectiveSettings`.
See `app/services/user_settings_service.py`'s own docstring for how the
two combine (`UserSettingsService.apply_overrides`).
"""

from enum import StrEnum


class UserSettingKey(StrEnum):
    """The subset of settings a household member can personally override
    on top of the household default — deliberately narrow (not
    "everything in `SettingKey`"), matching exactly what the
    `037_User_Profiles` brief itself named ("theme, assistant voice,
    etc."): a genuine personal preference, not deployment-wide
    configuration. See `docs/features/037_User_Profiles.md`'s own "Scope
    decision" for why e.g. `weather_location`/`homeassistant_base_url`
    stay household-wide, never per-profile."""

    THEME = "theme"
    TTS_VOICE = "tts_voice"
    DEFAULT_LANGUAGE = "default_language"
