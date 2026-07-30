import pytest
from sqlalchemy.orm import Session

from app.core.config import Theme
from app.repositories.settings_repository import SettingsRepository
from app.repositories.user_settings_repository import UserSettingsRepository
from app.services.settings_service import SettingsService
from app.services.user_settings_service import UserSettingsService


def _service(db_session: Session) -> UserSettingsService:
    return UserSettingsService(UserSettingsRepository(db_session))


class TestGetOverrides:
    def test_empty_when_nothing_has_been_overridden(self, db_session: Session) -> None:
        service = _service(db_session)

        assert service.get_overrides(1) == {}

    def test_reports_only_the_keys_that_have_been_set(self, db_session: Session) -> None:
        service = _service(db_session)
        service.set_theme_override(1, Theme.DARK)

        assert service.get_overrides(1) == {"theme": "dark"}


class TestApplyOverrides:
    def test_with_no_overrides_the_household_effective_settings_are_unchanged(
        self, db_session: Session
    ) -> None:
        service = _service(db_session)
        household = SettingsService(SettingsRepository(db_session)).get_effective_settings()

        result = service.apply_overrides(household, user_id=1)

        assert result == household

    def test_a_theme_override_replaces_default_theme_only(self, db_session: Session) -> None:
        service = _service(db_session)
        household = SettingsService(SettingsRepository(db_session)).get_effective_settings()
        service.set_theme_override(1, Theme.DARK)

        result = service.apply_overrides(household, user_id=1)

        assert result.default_theme == Theme.DARK
        assert result.tts_voice == household.tts_voice
        assert result.default_language == household.default_language

    def test_a_tts_voice_override_replaces_tts_voice_only(self, db_session: Session) -> None:
        service = _service(db_session)
        household = SettingsService(SettingsRepository(db_session)).get_effective_settings()
        service.set_tts_voice_override(1, "en_US-amy-medium")

        result = service.apply_overrides(household, user_id=1)

        assert result.tts_voice == "en_US-amy-medium"
        assert result.default_theme == household.default_theme

    def test_a_default_language_override_replaces_default_language_only(
        self, db_session: Session
    ) -> None:
        service = _service(db_session)
        household = SettingsService(SettingsRepository(db_session)).get_effective_settings()
        service.set_default_language_override(1, "es-ES")

        result = service.apply_overrides(household, user_id=1)

        assert result.default_language == "es-ES"
        assert result.default_theme == household.default_theme

    def test_overrides_are_scoped_per_user(self, db_session: Session) -> None:
        service = _service(db_session)
        household = SettingsService(SettingsRepository(db_session)).get_effective_settings()
        service.set_theme_override(1, Theme.DARK)

        result_for_other_user = service.apply_overrides(household, user_id=2)

        assert result_for_other_user.default_theme == household.default_theme

    def test_clearing_a_theme_override_reverts_to_the_household_default(
        self, db_session: Session
    ) -> None:
        service = _service(db_session)
        household = SettingsService(SettingsRepository(db_session)).get_effective_settings()
        service.set_theme_override(1, Theme.DARK)
        service.clear_theme_override(1)

        result = service.apply_overrides(household, user_id=1)

        assert result.default_theme == household.default_theme

    def test_clearing_a_tts_voice_override_reverts_to_the_household_default(
        self, db_session: Session
    ) -> None:
        service = _service(db_session)
        household = SettingsService(SettingsRepository(db_session)).get_effective_settings()
        service.set_tts_voice_override(1, "en_US-amy-medium")
        service.clear_tts_voice_override(1)

        result = service.apply_overrides(household, user_id=1)

        assert result.tts_voice == household.tts_voice

    def test_clearing_a_default_language_override_reverts_to_the_household_default(
        self, db_session: Session
    ) -> None:
        service = _service(db_session)
        household = SettingsService(SettingsRepository(db_session)).get_effective_settings()
        service.set_default_language_override(1, "es-ES")
        service.clear_default_language_override(1)

        result = service.apply_overrides(household, user_id=1)

        assert result.default_language == household.default_language

    def test_rejects_an_invalid_default_language_override(self, db_session: Session) -> None:
        service = _service(db_session)

        with pytest.raises(ValueError, match="BCP-47"):
            service.set_default_language_override(1, "not-a-real-tag!!")
