"""Business logic layering per-profile settings overrides
(037_User_Profiles) on top of the household-wide `EffectiveSettings`
(008_Settings). `apply_overrides()` is called by
app/api/v1/endpoints/settings.py's `GET /api/v1/settings` whenever a
valid user session is present — transparently overlaying the current
user's theme/TTS voice/language on top of the household default, without
changing that endpoint's contract for an unauthenticated caller (see
docs/features/037_User_Profiles.md's own "Backend Design").
"""

import dataclasses

from app.core.config import Theme
from app.core.validation import validate_language_tag, validate_short_text
from app.domain.settings import EffectiveSettings
from app.domain.user_settings import UserSettingKey
from app.repositories.user_settings_repository import UserSettingsRepository


class UserSettingsService:
    def __init__(self, repository: UserSettingsRepository) -> None:
        self._repository = repository

    def get_overrides(self, user_id: int) -> dict[str, str]:
        """The raw, unmerged overrides for `user_id` — used by
        `GET /api/v1/users/me/settings` (app/api/v1/endpoints/users.py) so
        the profile-editing UI can tell "no override, showing the
        household default" apart from "an override happens to match the
        household default", which `apply_overrides`'s merged result alone
        can't distinguish."""
        return self._repository.get_all_for_user(user_id)

    def apply_overrides(self, effective: EffectiveSettings, user_id: int) -> EffectiveSettings:
        overrides = self._repository.get_all_for_user(user_id)
        theme_override = overrides.get(UserSettingKey.THEME)
        tts_voice_override = overrides.get(UserSettingKey.TTS_VOICE)
        default_language_override = overrides.get(UserSettingKey.DEFAULT_LANGUAGE)
        return dataclasses.replace(
            effective,
            default_theme=(
                Theme(theme_override) if theme_override is not None else effective.default_theme
            ),
            tts_voice=(
                tts_voice_override if tts_voice_override is not None else effective.tts_voice
            ),
            default_language=(
                default_language_override
                if default_language_override is not None
                else effective.default_language
            ),
        )

    def set_theme_override(self, user_id: int, value: Theme) -> None:
        self._repository.set(user_id, UserSettingKey.THEME, value.value)

    def clear_theme_override(self, user_id: int) -> None:
        self._repository.delete(user_id, UserSettingKey.THEME)

    def set_tts_voice_override(self, user_id: int, value: str) -> None:
        validated = validate_short_text(value, "tts_voice")
        self._repository.set(user_id, UserSettingKey.TTS_VOICE, validated)

    def clear_tts_voice_override(self, user_id: int) -> None:
        self._repository.delete(user_id, UserSettingKey.TTS_VOICE)

    def set_default_language_override(self, user_id: int, value: str) -> None:
        validated = validate_language_tag(value, "default_language")
        self._repository.set(user_id, UserSettingKey.DEFAULT_LANGUAGE, validated)

    def clear_default_language_override(self, user_id: int) -> None:
        self._repository.delete(user_id, UserSettingKey.DEFAULT_LANGUAGE)
