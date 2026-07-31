"""Read/write runtime settings — a DB-backed override layer on top of the
env-driven defaults in app.core.config.Settings. `app_name`, `default_theme`,
`onboarding_complete`, `wake_word_enabled`, `stt_enabled`, `tts_enabled`,
`tts_voice`, `wake_word_model`, `wake_word_sensitivity`, `stt_model`,
`default_language`, `google_calendar_ics_url`, `photo_frame_enabled`,
`weather_location`, `news_feed_url`, and `homeassistant_base_url` are
managed here (`wake_word` itself is read-only/derived, not independently
overridable — see docs/features/011_Wake_Word.md); see
docs/features/008_Settings.md, docs/features/031_Voice_Settings.md,
docs/features/022_Google_Calendar.md, docs/features/023_Weather.md,
docs/features/024_News.md, and docs/features/041_Home_Assistant.md for
what's deliberately out of scope. `023_Weather`'s API key is deliberately
*not* here — it's a Secret, set via `PUT`/`DELETE /api/v1/weather/api-key`
(app/api/v1/endpoints/weather.py), never round-tripped through this
plain-text settings endpoint. `024_News` has no paired Secret at all — a
feed URL alone is not a credential. `041_Home_Assistant`'s long-lived
access token is a Secret too, same reasoning as `023_Weather`'s API key
— set via `PUT`/`DELETE /api/v1/plugins/home-assistant/token`
(plugins/home-assistant/router.py), the first Secret write endpoint
owned by a plugin rather than a core feature module.

`037_User_Profiles` extends `GET /settings` (only) to optionally overlay
the current household member's own personal overrides
(theme/tts_voice/default_language) on top of the values below, when a
valid user session is present — see `get_settings_endpoint`'s own
docstring. `PATCH /settings` is unaffected: it remains strictly
household-wide, exactly as before that feature; a user's personal
overrides are written via `PUT /api/v1/users/me/settings`
(app/api/v1/endpoints/users.py) instead.

`google_calendar_ics_url` was the first setting that's genuinely
*clearable* — every other field's `None` in `SettingsUpdate` means "don't
change this", but disconnecting a calendar is a real, intentional action.
`_google_calendar_ics_url_from_body` uses Pydantic's `model_fields_set` to
distinguish "the field was omitted" from "explicitly sent as null", the
same technique `019_Todo`'s `due_at`/`020_Shopping_List`'s `quantity`/
`021_Notes`' `title` already use for their own clearable fields — applied
here to `SettingsUpdate` for the first time, without changing any
existing field's "omitted = unchanged" behavior. `weather_location`
(`023_Weather`) and `news_feed_url` (`024_News`) both reuse the exact
same `_from_body` technique.
"""

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field, field_validator

from app.api.v1.deps import (
    get_current_user_optional,
    get_settings_service,
    get_user_settings_service,
)
from app.core.config import SttModel, Theme, WakeWordModel
from app.core.validation import validate_language_tag, validate_short_text
from app.domain.dashboard_layout import DASHBOARD_WIDGET_IDS, DashboardWidgetLayoutItem
from app.domain.settings import EffectiveSettings
from app.domain.users import User
from app.services.settings_service import SettingsService
from app.services.user_settings_service import UserSettingsService

router = APIRouter()


class DashboardLayoutItemBody(BaseModel):
    """Wire shape for one dashboard widget's order (its position in the
    containing list) and visibility — see
    app/domain/dashboard_layout.py's `DashboardWidgetLayoutItem`, which
    this mirrors field-for-field (`id` here vs. `widget_id` there, purely
    a naming convention: the domain layer prefers an unambiguous name
    since `id` alone reads as "the primary key of *what*", while the API
    layer's own `id` matches this app's existing snake_case-JSON,
    caller-provides-a-string-key convention, e.g. `ContextFactUpsert.key`)."""

    id: str
    visible: bool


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
    google_calendar_ics_url: str | None
    # UI-only feature toggle for the Aria dashboard redesign's on-page Photo
    # Frame panel/tile — not part of the voice pipeline, same shape as
    # wake_word_enabled/stt_enabled/tts_enabled above.
    photo_frame_enabled: bool
    weather_location: str | None
    news_feed_url: str | None
    # 030_Dynamic_UI: always the full, reconciled widget set (see
    # app/domain/dashboard_layout.py's parse_dashboard_layout) — every
    # known widget id appears exactly once, in display order.
    dashboard_layout: list[DashboardLayoutItemBody]
    # 041_Home_Assistant: the configured instance's base URL. The paired
    # long-lived access token is deliberately not here — it's a Secret,
    # set via PUT/DELETE /api/v1/plugins/home-assistant/token
    # (plugins/home-assistant/router.py), never round-tripped through
    # this plain-text settings endpoint.
    homeassistant_base_url: str | None
    # 051_Browser_Wake_Word: opt-in toggle for browser-side wake-word
    # detection — defaults to False, unlike wake_word_enabled/stt_enabled/
    # tts_enabled/photo_frame_enabled above (all default True).
    browser_wake_word_enabled: bool


class SettingsUpdate(BaseModel):
    """Partial update — omitted fields are left unchanged. `None` means
    "don't change this field", not "clear it", for every field *except*
    `google_calendar_ics_url`/`weather_location`/`news_feed_url` — see
    this module's own docstring."""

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
    google_calendar_ics_url: str | None = None
    photo_frame_enabled: bool | None = None
    weather_location: str | None = None
    news_feed_url: str | None = None
    # Omitted means "leave the layout unchanged" (the normal case here
    # too, same as every field above it) — there's no clearable-to-null
    # meaning for a layout (see SettingsService.update_dashboard_layout's
    # own docstring for why that's a deliberate difference from
    # google_calendar_ics_url/weather_location/news_feed_url).
    dashboard_layout: list[DashboardLayoutItemBody] | None = None
    homeassistant_base_url: str | None = None
    browser_wake_word_enabled: bool | None = None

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

    @field_validator("google_calendar_ics_url")
    @classmethod
    def _valid_google_calendar_ics_url(cls, value: str | None) -> str | None:
        return (
            validate_short_text(value, "google_calendar_ics_url", max_length=500)
            if value is not None
            else None
        )

    @field_validator("weather_location")
    @classmethod
    def _valid_weather_location(cls, value: str | None) -> str | None:
        return (
            validate_short_text(value, "weather_location", max_length=200)
            if value is not None
            else None
        )

    @field_validator("news_feed_url")
    @classmethod
    def _valid_news_feed_url(cls, value: str | None) -> str | None:
        return (
            validate_short_text(value, "news_feed_url", max_length=500)
            if value is not None
            else None
        )

    @field_validator("homeassistant_base_url")
    @classmethod
    def _valid_homeassistant_base_url(cls, value: str | None) -> str | None:
        return (
            validate_short_text(value, "homeassistant_base_url", max_length=500)
            if value is not None
            else None
        )

    @field_validator("dashboard_layout")
    @classmethod
    def _valid_dashboard_layout(
        cls, value: list[DashboardLayoutItemBody] | None
    ) -> list[DashboardLayoutItemBody] | None:
        """API-layer half of the same two checks
        app/domain/dashboard_layout.py's `validate_dashboard_layout`
        re-runs server-side (defense in depth) — rejecting here means a
        malformed request never even reaches the service layer. Doesn't
        require every known widget id to be present; see that function's
        own docstring for why."""
        if value is None:
            return None
        seen: set[str] = set()
        for item in value:
            if item.id not in DASHBOARD_WIDGET_IDS:
                raise ValueError(f"Unknown dashboard widget id: {item.id!r}")
            if item.id in seen:
                raise ValueError(f"Duplicate dashboard widget id: {item.id!r}")
            seen.add(item.id)
        return value


def _google_calendar_ics_url_from_body(body: SettingsUpdate) -> tuple[str | None, bool]:
    provided = "google_calendar_ics_url" in body.model_fields_set
    return body.google_calendar_ics_url, provided


def _weather_location_from_body(body: SettingsUpdate) -> tuple[str | None, bool]:
    provided = "weather_location" in body.model_fields_set
    return body.weather_location, provided


def _news_feed_url_from_body(body: SettingsUpdate) -> tuple[str | None, bool]:
    provided = "news_feed_url" in body.model_fields_set
    return body.news_feed_url, provided


def _homeassistant_base_url_from_body(body: SettingsUpdate) -> tuple[str | None, bool]:
    provided = "homeassistant_base_url" in body.model_fields_set
    return body.homeassistant_base_url, provided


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
        google_calendar_ics_url=effective.google_calendar_ics_url,
        photo_frame_enabled=effective.photo_frame_enabled,
        weather_location=effective.weather_location,
        news_feed_url=effective.news_feed_url,
        dashboard_layout=[
            DashboardLayoutItemBody(id=item.widget_id, visible=item.visible)
            for item in effective.dashboard_layout
        ],
        homeassistant_base_url=effective.homeassistant_base_url,
        browser_wake_word_enabled=effective.browser_wake_word_enabled,
    )


@router.get("/settings", response_model=SettingsResponse)
def get_settings_endpoint(
    service: SettingsService = Depends(get_settings_service),
    current_user: User | None = Depends(get_current_user_optional),
    user_settings_service: UserSettingsService = Depends(get_user_settings_service),
) -> SettingsResponse:
    """`037_User_Profiles`: when a valid user session is present (cookie
    or bearer token), the household-wide effective settings are
    transparently overlaid with that user's own personal overrides
    (theme/TTS voice/language — see UserSettingsService.apply_overrides)
    before being returned. An unauthenticated caller sees exactly the
    same household-wide response this endpoint always returned — this
    is purely additive, not a contract change."""
    effective = service.get_effective_settings()
    if current_user is not None:
        effective = user_settings_service.apply_overrides(effective, current_user.id)
    return _to_response(effective)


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
    ics_url, ics_url_provided = _google_calendar_ics_url_from_body(update)
    if ics_url_provided:
        service.update_google_calendar_ics_url(ics_url)
    if update.photo_frame_enabled is not None:
        service.update_photo_frame_enabled(update.photo_frame_enabled)
    weather_location, weather_location_provided = _weather_location_from_body(update)
    if weather_location_provided:
        service.update_weather_location(weather_location)
    news_feed_url, news_feed_url_provided = _news_feed_url_from_body(update)
    if news_feed_url_provided:
        service.update_news_feed_url(news_feed_url)
    homeassistant_base_url, homeassistant_base_url_provided = _homeassistant_base_url_from_body(
        update
    )
    if homeassistant_base_url_provided:
        service.update_homeassistant_base_url(homeassistant_base_url)
    if update.browser_wake_word_enabled is not None:
        service.update_browser_wake_word_enabled(update.browser_wake_word_enabled)
    if update.dashboard_layout is not None:
        service.update_dashboard_layout(
            [
                DashboardWidgetLayoutItem(widget_id=item.id, visible=item.visible)
                for item in update.dashboard_layout
            ]
        )

    return _to_response(service.get_effective_settings())
