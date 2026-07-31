"""Domain-level concepts for the settings subsystem — framework-independent,
no SQLAlchemy or Pydantic-BaseSettings coupling. See
docs/architecture/03_DATABASE_DESIGN.md and docs/features/008_Settings.md.
"""

from dataclasses import dataclass
from enum import StrEnum

from app.core.config import SttModel, Theme, WakeWordModel
from app.domain.dashboard_layout import DashboardWidgetLayoutItem


class SettingKey(StrEnum):
    """Keys of the settings this feature manages today. Adding a new
    setting: a key here, a case in SettingsService, and a field on the
    API's SettingsResponse/SettingsUpdate — no database migration, since
    the settings table is a generic key/value store (see
    app/db/models.py's SettingModel)."""

    APP_NAME = "app_name"
    DEFAULT_THEME = "default_theme"
    ONBOARDING_COMPLETE = "onboarding_complete"
    WAKE_WORD_ENABLED = "wake_word_enabled"
    STT_ENABLED = "stt_enabled"
    TTS_ENABLED = "tts_enabled"
    TTS_VOICE = "tts_voice"
    # 031_Voice_Settings: extends wake-word/STT's previously env-only knobs
    # to genuine DB overrides, same tier as tts_voice above.
    WAKE_WORD_MODEL = "wake_word_model"
    WAKE_WORD_SENSITIVITY = "wake_word_sensitivity"
    STT_MODEL = "stt_model"
    DEFAULT_LANGUAGE = "default_language"
    # 022_Google_Calendar: a per-household calendar feed URL, the same
    # DB-override-with-env-fallback tier as tts_voice above (a genuine
    # personal preference, not a deployment-wide choice like
    # SEARCH_PROVIDER_URL, which has no DB override of its own).
    GOOGLE_CALENDAR_ICS_URL = "google_calendar_ics_url"
    # UI feature toggle (ui/redo-1's Aria dashboard redesign) — same
    # on/off-tile pattern as wake_word_enabled/stt_enabled/tts_enabled, not a
    # voice-pipeline concern. Defaults to True, no env-driven default exists.
    PHOTO_FRAME_ENABLED = "photo_frame_enabled"
    # 023_Weather: the configured location (a city name/"City,CC" query,
    # or "lat,lon"), the same clearable-back-to-unset tier
    # `google_calendar_ics_url` established — a genuine personal
    # preference, not a secret (unlike the API key that pairs with it,
    # which is a Secret via SecretsService, never a Setting — see
    # app/api/v1/endpoints/weather.py).
    WEATHER_LOCATION = "weather_location"
    # 024_News: a user-supplied RSS/Atom feed URL, the same clearable-
    # back-to-unset tier `google_calendar_ics_url`/`weather_location`
    # established — needs no API key/Secret, unlike weather's, since a
    # feed URL alone is not a credential.
    NEWS_FEED_URL = "news_feed_url"
    # 030_Dynamic_UI: the dashboard's user-configurable widget
    # order/visibility — a JSON-encoded string (see
    # app/domain/dashboard_layout.py's serialize_dashboard_layout), the
    # same "generic key/value, no schema migration" shape every other
    # setting here already uses. A genuine personal preference, the same
    # tier as tts_voice/weather_location — no env-driven default exists
    # (there's nothing to configure at deployment time, only per-user).
    DASHBOARD_LAYOUT = "dashboard_layout"
    # 041_Home_Assistant: the configured instance's base URL (e.g.
    # "http://homeassistant.local:8123"), the same clearable-back-to-
    # unset tier `google_calendar_ics_url`/`weather_location` established
    # — a genuine personal/deployment preference, not a secret (unlike
    # the long-lived access token that pairs with it, which is a Secret
    # via SecretsService, never a Setting — see
    # plugins/home-assistant/router.py, mirroring weather's own
    # location-vs-API-key split exactly).
    HOMEASSISTANT_BASE_URL = "homeassistant_base_url"
    # 051_Browser_Wake_Word: opt-in toggle for browser-side (client)
    # wake-word detection — deliberately defaults to False, unlike every
    # other on/off-tile setting above (wake_word_enabled/stt_enabled/
    # tts_enabled/photo_frame_enabled all default True). Enabling it means
    # the browser will request microphone access and download several MB
    # of WASM+ONNX assets, so it's a genuine per-viewer opt-in, not a
    # deployment default — see docs/features/051_Browser_Wake_Word.md.
    BROWSER_WAKE_WORD_ENABLED = "browser_wake_word_enabled"


@dataclass(frozen=True)
class EffectiveSettings:
    """The resolved value of every managed setting. `app_name`/`default_theme`
    fall back to the env-driven default from `app.core.config.Settings` when
    no override exists; `onboarding_complete` has no env-driven concept — it
    defaults to `False` (never onboarded) until explicitly set `True`.
    `wake_word` has no override of its own — it's derived from `app_name`
    (or the `WAKE_WORD` env pin, if set) by `SettingsService`, not persisted;
    `wake_word_enabled` defaults to `True` and is the on/off toggle for
    always-on listening (see docs/features/011_Wake_Word.md). `stt_enabled`
    is the same pattern for speech-to-text (see
    docs/features/012_Speech_To_Text.md), also defaulting to `True`.
    `tts_voice` follows `app_name`/`default_theme`'s pattern (DB override,
    else the env default) rather than `wake_word`/`stt`'s deployment-only
    knobs — voice selection is meant to be a genuine per-deployment
    preference, not just infra config (see
    docs/features/013_Text_To_Speech.md); `tts_enabled` mirrors
    `wake_word_enabled`/`stt_enabled`.

    `wake_word_model`/`wake_word_sensitivity`/`stt_model`/`default_language`
    (`031_Voice_Settings`) follow `tts_voice`'s exact pattern — a DB override
    if one exists, else the env default — extending it to the remaining
    voice-pipeline knobs that were previously env-only. `wake_word` itself
    (the cosmetic derived phrase) is unchanged: still not independently
    overridable, see docs/features/011_Wake_Word.md.

    `google_calendar_ics_url` (`022_Google_Calendar`) also follows
    `tts_voice`'s pattern — a DB override if one exists, else the env
    default (which is always `None`, since there's no sensible non-empty
    calendar URL to default to). `None` means the calendar integration is
    disabled.

    `photo_frame_enabled` (`ui/redo-1`) follows `wake_word_enabled`/
    `stt_enabled`/`tts_enabled`'s on/off-tile pattern — defaults to `True`,
    no env-driven default exists.

    `weather_location` (`023_Weather`) follows `google_calendar_ics_url`'s
    exact pattern — a DB override if one exists, else the env default
    (always `None`, since there's no sensible non-empty location to
    default to). `None` means the weather feature is disabled. The
    OpenWeatherMap API key that pairs with it is deliberately not a field
    here — it's a Secret (see app/services/secrets_service.py), resolved
    separately by app/api/v1/endpoints/weather.py, never plain settings
    text.

    `news_feed_url` (`024_News`) follows the exact same pattern as
    `google_calendar_ics_url`/`weather_location` — a DB override if one
    exists, else the env default (always `None`). `None` means the news
    feature is disabled. Unlike `weather_location`, there is no paired
    Secret at all: an RSS/Atom feed URL is not a credential, so this is
    the entire configuration surface for the feature.

    `dashboard_layout` (`030_Dynamic_UI`) has no env-driven default at
    all (unlike every field above) — `app/services/settings_service.py`
    resolves it via `app/domain/dashboard_layout.py`'s
    `parse_dashboard_layout()`, which already returns
    `default_dashboard_layout()`'s "every widget, original order, all
    visible" shape when nothing is stored, so there's no separate
    env-config concept to fall back to here.

    `homeassistant_base_url` (`041_Home_Assistant`) follows
    `google_calendar_ics_url`'s/`weather_location`'s exact pattern — a
    DB override if one exists, else the env default (always `None`,
    since there's no sensible non-empty Home Assistant URL to default
    to). `None` means the integration is disabled. The long-lived
    access token that pairs with it is deliberately not a field here —
    it's a Secret (see app/services/secrets_service.py), resolved
    separately by plugins/home-assistant/router.py, never plain
    settings text.

    `browser_wake_word_enabled` (`051_Browser_Wake_Word`) follows the same
    on/off-tile shape as `wake_word_enabled`/`stt_enabled`/`tts_enabled`/
    `photo_frame_enabled`, but defaults to `False` — see this field's own
    SettingKey docstring for why."""

    app_name: str
    default_theme: Theme
    onboarding_complete: bool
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
    photo_frame_enabled: bool
    weather_location: str | None
    news_feed_url: str | None
    dashboard_layout: list[DashboardWidgetLayoutItem]
    homeassistant_base_url: str | None
    browser_wake_word_enabled: bool
