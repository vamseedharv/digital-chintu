"""Read/write runtime settings — a DB-backed override layer on top of the
env-driven defaults in app.core.config.Settings. `app_name`, `default_theme`,
`onboarding_complete`, `wake_word_enabled`, `stt_enabled`, `tts_enabled`,
`tts_voice`, `wake_word_model`, `wake_word_sensitivity`, `stt_model`,
`default_language`, `color_theme`, `glow_intensity`, `motion_energy`, and
`photo_frame_enabled` are managed here (`wake_word` itself is read-only/
derived, not independently overridable — see docs/features/011_Wake_Word.md);
see docs/features/008_Settings.md and docs/features/031_Voice_Settings.md for
what's deliberately out of scope."""

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field, field_validator

from app.api.v1.deps import get_settings_service
from app.core.config import ColorTheme, GlowIntensity, MotionEnergy, SttModel, Theme, WakeWordModel
from app.core.validation import validate_language_tag, validate_short_text
from app.domain.settings import EffectiveSettings
from app.services.settings_service import SettingsService

router = APIRouter()


class SettingsResponse(BaseModel):
    app_name: str
    default_theme: Theme
    onboarding_complete: bool
    # Read-only — derived from app_name, not independently settable. See
    # docs/features/011_Wake_Word.md.
    wake_word: str
    wake_word_enabled: bool
    stt_enabled: bool
    tts_enabled: bool
    tts_voice: str
    wake_word_model: WakeWordModel
    wake_word_sensitivity: float
    stt_model: SttModel
    default_language: str
    color_theme: ColorTheme
    glow_intensity: GlowIntensity
    motion_energy: MotionEnergy
    photo_frame_enabled: bool


class SettingsUpdate(BaseModel):
    """Partial update — omitted fields are left unchanged. `None` means
    "don't change this field", not "clear it"; there's no concept of an
    unset assistant name or theme to clear it to."""

    app_name: str | None = None
    default_theme: Theme | None = None
    onboarding_complete: bool | None = None
    wake_word_enabled: bool | None = None
    stt_enabled: bool | None = None
    tts_enabled: bool | None = None
    tts_voice: str | None = None
    wake_word_model: WakeWordModel | None = None
    wake_word_sensitivity: float | None = Field(default=None, ge=0.0, le=1.0)
    stt_model: SttModel | None = None
    default_language: str | None = None
    color_theme: ColorTheme | None = None
    glow_intensity: GlowIntensity | None = None
    motion_energy: MotionEnergy | None = None
    photo_frame_enabled: bool | None = None

    @field_validator("app_name")
    @classmethod
    def _valid_app_name(cls, value: str | None) -> str | None:
        return validate_short_text(value, "app_name") if value is not None else None

    @field_validator("tts_voice")
    @classmethod
    def _valid_tts_voice(cls, value: str | None) -> str | None:
        return validate_short_text(value, "tts_voice") if value is not None else None

    @field_validator("default_language")
    @classmethod
    def _valid_default_language(cls, value: str | None) -> str | None:
        return validate_language_tag(value, "default_language") if value is not None else None


def _to_response(effective: EffectiveSettings) -> SettingsResponse:
    return SettingsResponse(
        app_name=effective.app_name,
        default_theme=effective.default_theme,
        onboarding_complete=effective.onboarding_complete,
        wake_word=effective.wake_word,
        wake_word_enabled=effective.wake_word_enabled,
        stt_enabled=effective.stt_enabled,
        tts_enabled=effective.tts_enabled,
        tts_voice=effective.tts_voice,
        wake_word_model=effective.wake_word_model,
        wake_word_sensitivity=effective.wake_word_sensitivity,
        stt_model=effective.stt_model,
        default_language=effective.default_language,
        color_theme=effective.color_theme,
        glow_intensity=effective.glow_intensity,
        motion_energy=effective.motion_energy,
        photo_frame_enabled=effective.photo_frame_enabled,
    )


@router.get("/settings", response_model=SettingsResponse)
def get_settings_endpoint(
    service: SettingsService = Depends(get_settings_service),
) -> SettingsResponse:
    return _to_response(service.get_effective_settings())


@router.patch("/settings", response_model=SettingsResponse)
def update_settings_endpoint(
    update: SettingsUpdate,
    service: SettingsService = Depends(get_settings_service),
) -> SettingsResponse:
    if update.app_name is not None:
        service.update_app_name(update.app_name)
    if update.default_theme is not None:
        service.update_default_theme(update.default_theme)
    if update.onboarding_complete is not None:
        service.update_onboarding_complete(update.onboarding_complete)
    if update.wake_word_enabled is not None:
        service.update_wake_word_enabled(update.wake_word_enabled)
    if update.stt_enabled is not None:
        service.update_stt_enabled(update.stt_enabled)
    if update.tts_enabled is not None:
        service.update_tts_enabled(update.tts_enabled)
    if update.tts_voice is not None:
        service.update_tts_voice(update.tts_voice)
    if update.wake_word_model is not None:
        service.update_wake_word_model(update.wake_word_model)
    if update.wake_word_sensitivity is not None:
        service.update_wake_word_sensitivity(update.wake_word_sensitivity)
    if update.stt_model is not None:
        service.update_stt_model(update.stt_model)
    if update.default_language is not None:
        service.update_default_language(update.default_language)
    if update.color_theme is not None:
        service.update_color_theme(update.color_theme)
    if update.glow_intensity is not None:
        service.update_glow_intensity(update.glow_intensity)
    if update.motion_energy is not None:
        service.update_motion_energy(update.motion_energy)
    if update.photo_frame_enabled is not None:
        service.update_photo_frame_enabled(update.photo_frame_enabled)

    return _to_response(service.get_effective_settings())
