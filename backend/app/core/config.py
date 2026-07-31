"""Application configuration, loaded from environment variables / .env file."""

from enum import StrEnum
from functools import lru_cache

from pydantic import Field, ValidationInfo, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from app.core.validation import validate_language_tag, validate_short_text


class Environment(StrEnum):
    """Deployment profile — drives which config-validation rules apply."""

    DEVELOPMENT = "development"
    TESTING = "testing"
    PRODUCTION = "production"


class Theme(StrEnum):
    """Default theme preference, before any per-user override."""

    LIGHT = "light"
    DARK = "dark"
    SYSTEM = "system"


class WakeWordModel(StrEnum):
    """The pretrained openWakeWord models available today — see
    docs/architecture/07_DEPLOYMENT.md's "Wake phrase vs. acoustic model":
    none matches an arbitrary assistant name, so this is the actual
    enumerable choice a user is making, not a free-text wake phrase (see
    docs/features/031_Voice_Settings.md)."""

    ALEXA = "alexa"
    CHINTU = "chintu"
    HEY_MYCROFT = "hey_mycroft"
    HEY_JARVIS = "hey_jarvis"
    HEY_RHASSPY = "hey_rhasspy"


class SttModel(StrEnum):
    """A curated subset of whisper.cpp's standard model catalog — matches
    docs/architecture/07_DEPLOYMENT.md's "Speech-to-Text" sizing table
    (tiny/base/small, each with an English-only `.en` variant). Deliberately
    excludes medium/large: the deployment doc calls those "desktop/server
    hardware only", not a fit for this project's Pi-first default posture
    (see docs/features/031_Voice_Settings.md)."""

    TINY = "tiny"
    TINY_EN = "tiny.en"
    BASE = "base"
    BASE_EN = "base.en"
    SMALL = "small"
    SMALL_EN = "small.en"


class Settings(BaseSettings):
    """Runtime configuration. All values can be overridden via environment variables."""

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "Chintu"
    app_env: Environment = Environment.DEVELOPMENT
    # Defaults to False so an accidental deployment without an explicit .env
    # doesn't leak verbose tracebacks. Local dev enables it via .env.example.
    debug: bool = False

    api_v1_prefix: str = "/api/v1"

    log_level: str = "INFO"
    log_dir: str = "logs"
    # 043_Logging: rotation policy for app/core/logging.py's RotatingFileHandler
    # — bounded total disk use is the point on Pi-class hardware's limited SD
    # card storage, not the exact numbers, so both are tunable rather than
    # hardcoded. Defaults (5MB active file, 3 backups) cap total log storage
    # at ~20MB, the same footprint this app has run with unconfigured since
    # `core/logging.py` first existed.
    log_max_bytes: int = Field(default=5 * 1024 * 1024, ge=102_400, le=104_857_600)
    log_backup_count: int = Field(default=3, ge=0, le=20)

    # 044_Monitoring: how much free disk space (as a percentage of total)
    # GET /api/v1/health/detailed requires before reporting the "disk_space"
    # dependency check as healthy — a Raspberry Pi's SD card is the deployment
    # target most likely to run genuinely low, unlike a typical Linux/Docker
    # host. Env-only deployment knob, same tier as
    # notification_history_limit/session_memory_max_turns — not a per-user
    # preference.
    health_min_disk_free_percent: float = Field(default=10.0, ge=0.0, le=100.0)

    # Comma-separated list of allowed CORS origins, e.g. "http://localhost:5173,http://localhost:3000"
    cors_origins: str = "http://localhost:5173"

    database_url: str = "sqlite:///./data/chintu.db"

    # Assistant identity/behavior defaults. `app_name` is the assistant's
    # display/spoken name (CLAUDE.md: "never hardcoded") — these are the
    # values before any DB override, see docs/features/008_Settings.md.
    #
    # `wake_word` is `None` unless an operator pins an exact phrase via
    # WAKE_WORD — the *effective* phrase (what /api/v1/config and
    # /api/v1/settings actually report) defaults to "Hey {app_name}" instead,
    # computed in app/services/settings_service.py so it tracks a DB-overridden
    # app_name too. See docs/features/011_Wake_Word.md for why the phrase text
    # is decoupled from which acoustic model is listening. `wake_word`
    # itself has no DB override of its own — same reasoning, unchanged by
    # 031_Voice_Settings (see that doc's Non-goals).
    wake_word: str | None = None
    default_theme: Theme = Theme.SYSTEM
    # DB-overridable as of 031_Voice_Settings (an obvious extension 008
    # explicitly flagged — "once a real need exists (voice/multilingual
    # features)" — this is that need): governs the language passed to
    # whisper.cpp for STT (see app/core/voice/stt_runtime.py). A BCP-47-style
    # tag; whisper.cpp itself only wants the primary subtag (e.g. "en" from
    # "en-US"), derived at the point of use, not stored pre-truncated.
    default_language: str = "en-US"

    # Wake-word detection (docs/features/011_Wake_Word.md). Env-only
    # defaults, but `wake_word_model`/`wake_word_sensitivity` are now also
    # genuinely DB-overridable (`031_Voice_Settings`, same pattern
    # `013_Text_To_Speech` established for `tts_voice`) — these are just
    # the values before any override. `wake_word_preroll_seconds`/
    # `voice_audio_device` remain env-only deployment knobs (not asked for
    # in 031's scope). Detection itself is an opt-in extra (`pip install
    # '.[voice]'`); these fields are harmless to set even when that extra
    # isn't installed. Still read once at startup, not hot-reloaded — same
    # documented limitation as wake_word_enabled/stt_enabled below.
    wake_word_model: WakeWordModel = WakeWordModel.HEY_JARVIS
    wake_word_sensitivity: float = Field(default=0.5, ge=0.0, le=1.0)
    wake_word_preroll_seconds: float = Field(default=1.0, ge=0.0, le=10.0)
    # Empty string means "use the system's default audio input device."
    voice_audio_device: str = ""

    # Speech-to-text (docs/features/012_Speech_To_Text.md). Also an opt-in
    # `voice` extra (whisper.cpp via pywhispercpp). `stt_model` is now
    # DB-overridable too (`031_Voice_Settings`) — this is just the default
    # before any override. "tiny.en" is the default deliberately, not
    # "base"/"small": it's the only size that fits comfortably inside
    # docker-compose.yml's existing 512m backend mem_limit (~273MB RAM)
    # alongside the rest of the app; "base" (~388MB) is tight, "small"
    # (~852MB) doesn't fit at all without raising that limit — see
    # 07_DEPLOYMENT.md's "Speech-to-Text" section for the full
    # accuracy-vs-Pi-feasibility trade-off (still worth knowing even though
    # a user can now pick a heavier model via Settings).
    stt_model: SttModel = SttModel.TINY_EN
    # How long to record after a wake event before transcribing. Env-only —
    # not asked for in 031's scope.
    stt_utterance_seconds: float = Field(default=5.0, ge=1.0, le=30.0)

    # Text-to-speech (docs/features/013_Text_To_Speech.md). Also an opt-in
    # `voice` extra (`piper-tts`) — but note piper-tts's actively-maintained
    # package is GPL-3.0-or-later (the original MIT rhasspy/piper is
    # archived/unmaintained), unlike the other voice-pipeline deps. Kept
    # strictly opt-in and never bundled/distributed by this repo — see
    # 07_DEPLOYMENT.md's "Text-to-Speech" section for the full rationale.
    # "en_US-lessac-low" is the default deliberately: the low quality tier
    # is 3-5x faster than high on constrained hardware, and lessac is the
    # voice used throughout Piper's own reference documentation.
    #
    # This default is *also* exposed as a genuinely DB-overridable setting
    # (`tts_voice`, see domain/settings.py) — "voice selection exposed via
    # Settings" was an explicit deliverable for 013, and `031_Voice_Settings`
    # extends the same DB-override treatment to wake_word_model/
    # wake_word_sensitivity/stt_model/default_language above. Still read
    # once at startup, not hot-reloaded — same documented limitation as
    # wake_word_enabled/stt_enabled.
    tts_voice: str = "en_US-lessac-low"
    # Where downloaded voice models are cached. Defaults to the same data/
    # directory as the SQLite database (not plugins_dir's convention, since
    # this is process-owned cache data, not a host-authored drop-in
    # directory). Docker overrides this to land inside the existing
    # backend-data volume, same as DATABASE_URL, so downloaded voices
    # survive container restarts — no network needed after the first
    # successful download of a given voice (offline-first).
    tts_models_dir: str = "./data/piper-voices"

    # Web search (docs/features/034_Search.md). Opt-in via configuration,
    # not a package extra like the voice pipeline — httpx is a lightweight,
    # always-available base dependency (no native library, no GPL/CC-NC
    # licensing concern), so there's no reason to gate this behind `pip
    # install '.[voice]'`-style opt-in. `None` (default) means search is
    # disabled: GET /api/v1/search/status reports why, POST /api/v1/search
    # returns 503, and the "search" built-in intent responds with a
    # friendly "not configured" message instead of crashing. Point this at
    # a self-hosted SearXNG instance (recommended) or a public one you
    # trust — see 034_Search.md's "Provider decision" for why SearXNG over
    # a paid/free-tier commercial API or DuckDuckGo's Instant Answer API.
    search_provider_url: str | None = None
    search_max_results: int = Field(default=5, ge=1, le=20)
    search_timeout_seconds: float = Field(default=5.0, ge=1.0, le=30.0)

    # Reminders (docs/features/017_Reminders.md). How often the scheduler
    # sweeps for due reminders — a poll interval, not per-reminder
    # precision (see app/core/reminders/runtime.py's own docstring for why
    # polling beats one APScheduler job per reminder). Env-only deployment
    # knob, same tier as the voice pipeline's audio-buffer settings — not
    # a per-user preference. Kept low enough (30s default) that a
    # reminder is never late by more than that, without polling so often
    # it matters for a household-scale reminder count.
    reminder_check_interval_seconds: float = Field(default=30.0, ge=1.0, le=3600.0)

    # Alarms (docs/features/018_Alarms.md). Reuses the same recurring-
    # sweep-via-scheduler pattern as reminders above (shared scheduler
    # instance, see app/core/scheduler.py), but registers its own job and
    # its own, tighter default interval — alarms have a stricter "don't be
    # late" expectation than reminders (see app/core/alarms/runtime.py).
    # `alarm_grace_period_seconds` bounds how long past its scheduled
    # wall-clock time an alarm can still fire (see app/domain/alarms.py's
    # `is_alarm_due`) — long enough to survive normal scheduler jitter,
    # short enough that a multi-hour backend outage doesn't cause an
    # alarm to ring hours late, unlike a reminder (which should still
    # notify however late).
    alarm_check_interval_seconds: float = Field(default=15.0, ge=1.0, le=3600.0)
    alarm_grace_period_seconds: float = Field(default=300.0, ge=1.0, le=3600.0)

    # Shared WebSocket connection registry (052_Cloud_Voice_Endpoints, 052c —
    # see app/core/ws_registry.py). How often each broadcaster (conversation,
    # notifications) proactively pings its own connections to bound how long
    # a silently-dead connection can linger between real broadcasts. Env-only
    # deployment knob, same tier as the reminder/alarm check intervals above.
    ws_heartbeat_interval_seconds: float = Field(default=30.0, ge=1.0, le=3600.0)

    # In-app notification center (docs/features/029_Notifications.md) — the
    # real `NotificationSink` implementation `017`/`018` originally
    # stubbed an interface for. Unlike reminders/todos/etc. (small "by
    # household scale" alone), notification history accumulates over time
    # with no natural cap, so this bounds it directly: the oldest
    # notifications beyond this count are pruned on every new write (see
    # app/services/notification_service.py). Env-only deployment knob,
    # same tier as youtube_max_results/news_max_headlines above — not a
    # per-user preference.
    notification_history_limit: int = Field(default=200, ge=10, le=2000)

    # Plugin extension point (docs/architecture/05_PLUGIN_SDK.md). Relative
    # paths resolve against the process's working directory, same as log_dir
    # — the default matches running `uvicorn` from `backend/` (native dev),
    # landing on the repo-root `plugins/`. Docker overrides both to absolute
    # container paths, same pattern as DATABASE_URL.
    # Short-term conversational memory (docs/features/016_Session_Memory.md).
    # In-memory only, per-process — see that doc's "Persistence decision"
    # for why this isn't DB-backed like app_name/default_theme. Deployment
    # -level knobs, env-only, same tier as stt_utterance_seconds/
    # wake_word_preroll_seconds above (not a per-user preference).
    session_memory_max_turns: int = Field(default=10, ge=1, le=100)
    session_memory_ttl_seconds: float = Field(default=300.0, ge=1.0)

    # Read-only Google Calendar integration (docs/features/022_Google_
    # Calendar.md) via a calendar's "secret address in iCal format" feed
    # URL — deliberately not OAuth (see that doc's "Precondition check":
    # this repo has no real secrets-management story yet, and BACKLOG.md
    # scopes that decision to "before Phase 5" — bringing OAuth token
    # storage forward one phase early would mean solving it ad hoc).
    # `google_calendar_ics_url` is DB-overridable (see domain/settings.py)
    # unlike `search_provider_url` above: a calendar feed is a personal
    # choice ("whose calendar"), not a deployment one, the same
    # "genuine per-deployment preference" reasoning `tts_voice` already
    # established for itself. `None` (the only sensible default — there's
    # no non-empty calendar URL to default to) means the feature is
    # disabled: GET /api/v1/calendar/status reports why, GET
    # /api/v1/calendar/events returns 503. `calendar_lookahead_days`/
    # `calendar_max_events`/`calendar_timeout_seconds` are env-only
    # deployment knobs, the same tier as `search_max_results`/
    # `search_timeout_seconds`.
    google_calendar_ics_url: str | None = None
    calendar_lookahead_days: int = Field(default=14, ge=1, le=90)
    calendar_max_events: int = Field(default=10, ge=1, le=50)
    calendar_timeout_seconds: float = Field(default=10.0, ge=1.0, le=30.0)

    # Secrets management (groundwork for Phase 5 integrations — see
    # docs/architecture/06_SECURITY.md's "Secrets management" section and
    # BACKLOG.md's "Decide a secrets-management story before Phase 5"
    # item, which this resolves). `None` (default) means secret storage
    # is unavailable: SecretsService.available reports that, and every
    # Phase 5 feature needing a real credential (e.g. weather_api_key)
    # degrades to its own "not configured" fail-soft message — exactly
    # like search_provider_url/google_calendar_ics_url being unset.
    # Env-only, deliberately never DB-overridable: the database is
    # exactly what this key protects, so the key itself must live
    # outside it. Generate one with:
    # `python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"`
    secret_encryption_key: str | None = None

    # Weather (docs/features/023_Weather.md) — current conditions + short
    # forecast via OpenWeatherMap's free tier (see that doc's "Provider
    # decision" for why OpenWeatherMap over Open-Meteo: a real API key
    # was wanted here specifically to prove out the secrets-management
    # mechanism above against a genuine credential). `weather_location`
    # is DB-overridable (see domain/settings.py) exactly like
    # google_calendar_ics_url above — a personal choice ("where"), not a
    # deployment one. `None` (the only sensible default) means the
    # feature is disabled. `weather_api_key` itself is a Secret
    # (SecretsService), not a Setting — see
    # app/api/v1/endpoints/weather.py; there is deliberately no env var
    # for it here, unlike search_provider_url/google_calendar_ics_url,
    # since an API key belongs in the encrypted store, never plain
    # config. `weather_forecast_periods` (OpenWeatherMap's free 5-day/
    # 3-hour-step forecast returns up to 40 entries; 8 = the next 24h) and
    # `weather_timeout_seconds` are env-only deployment knobs, the same
    # tier as calendar_lookahead_days/calendar_timeout_seconds above.
    weather_location: str | None = None
    weather_forecast_periods: int = Field(default=8, ge=1, le=40)
    weather_timeout_seconds: float = Field(default=10.0, ge=1.0, le=30.0)

    # News (docs/features/024_News.md) — a dashboard headline feed from a
    # user-supplied RSS/Atom feed URL. No API key/Secret is needed at
    # all: unlike weather_location's paired weather_api_key, a feed URL
    # alone is not a credential — see that doc's "Provider decision" for
    # why a bring-your-own RSS/Atom feed was chosen over any specific
    # paid/keyed news API. `news_feed_url` is DB-overridable (see
    # domain/settings.py), the same personal-choice tier as
    # google_calendar_ics_url/weather_location above. `None` (the only
    # sensible default) means the feature is disabled.
    # `news_max_headlines`/`news_timeout_seconds` are env-only deployment
    # knobs, the same tier as calendar_max_events/calendar_timeout_seconds.
    news_feed_url: str | None = None
    news_max_headlines: int = Field(default=10, ge=1, le=50)
    news_timeout_seconds: float = Field(default=10.0, ge=1.0, le=30.0)

    # Spotify playback control (docs/features/025_Spotify.md) — the app's
    # first OAuth (Authorization Code flow) integration, against a user's
    # own Spotify account via their own Spotify Developer Dashboard app.
    # All three credentials involved (client_id, client_secret,
    # refresh_token) are Secrets (SecretsService), never Settings — see
    # app/api/v1/endpoints/spotify.py; there's no plain-config field for
    # any of them here, unlike weather_location/news_feed_url, since none
    # of the three is a non-sensitive, per-household "preference".
    #
    # `spotify_redirect_uri` is env-only, deliberately not DB-overridable
    # — it must exactly match the redirect URI registered in the user's
    # Spotify Developer Dashboard app, which is a property of *how this
    # backend is reachable* (deployment topology), not a household
    # preference, the same tier as `cors_origins`. `None` (default) means
    # the OAuth handshake can't start: GET /api/v1/spotify/authorize
    # reports "not configured" rather than building a broken redirect.
    # `spotify_frontend_redirect_url` is where the backend sends the
    # user's browser back to once the handshake completes (success or
    # error) — same env-only tier, defaults to the dashboard's own local
    # dev Settings page. `spotify_timeout_seconds` is the same kind of
    # env-only deployment knob as weather_timeout_seconds/
    # news_timeout_seconds above.
    spotify_redirect_uri: str | None = None
    spotify_frontend_redirect_url: str = "http://localhost:5173/settings"
    spotify_timeout_seconds: float = Field(default=10.0, ge=1.0, le=30.0)

    # YouTube search (docs/features/026_YouTube.md) — a search/playback
    # surface for YouTube content via the official YouTube Data API v3
    # (search only) plus the official IFrame Player API (playback,
    # entirely client-side, no credential of any kind). See that doc's
    # "Provider decision" for why yt-dlp was considered and rejected:
    # stream-extraction tools are under active technical countermeasures
    # (YouTube's "SABR" blocking) and a 2026 federal lawsuit invoking the
    # DMCA's anti-circumvention provision specifically over yt-dlp usage
    # — a materially worse maintenance/legal posture than an official,
    # documented, free-quota Google API. `youtube_api_key` itself is a
    # Secret (SecretsService), not a Setting — see
    # app/api/v1/endpoints/youtube.py; there is deliberately no env var
    # for it here, same reasoning as `weather_api_key`. Unlike Weather,
    # there is no paired Setting at all — a search query is per-request
    # input, not a stored household preference, so the API key is this
    # feature's entire configuration surface.
    # `youtube_max_results`/`youtube_timeout_seconds` are env-only
    # deployment knobs, the same tier as
    # search_max_results/search_timeout_seconds above.
    youtube_max_results: int = Field(default=10, ge=1, le=50)
    youtube_timeout_seconds: float = Field(default=10.0, ge=1.0, le=30.0)

    # Photo Frame slideshow (docs/features/027_Photo_Frame.md) — an
    # ambient slideshow sourced from a local directory of images an
    # operator points this at. `photo_frame_directory` is env-only,
    # deliberately not DB-overridable — same tier as `plugins_dir`
    # below, not `weather_location`/`google_calendar_ics_url`: a
    # filesystem path is a property of *this specific machine running
    # the backend* (deployment topology), not a household preference
    # entered through a web form, the same reasoning
    # `spotify_redirect_uri` already established for itself. `None`
    # (default) means the feature is disabled: GET /api/v1/photos/status
    # reports that, GET /api/v1/photos returns 503 — the *separate*,
    # already-existing `photo_frame_enabled` Setting
    # (app/domain/settings.py) only controls whether the dashboard shows
    # the panel/page at all, independent of whether a real photo source
    # is actually configured underneath it, the same "two independent
    # axes" split every other Phase 5 feature's Setting-vs-Secret (or
    # here, Setting-vs-deployment-config) pairing already established.
    # `photo_frame_slide_seconds` is how long each photo shows before
    # advancing — reported via GET /api/v1/photos/status since the
    # frontend's rotation timer needs it, the only Phase 5 feature that
    # exposes an env-only numeric knob to a client this way.
    # `photo_frame_max_photos` bounds the listing response, the same
    # tier as `youtube_max_results`/`news_max_headlines` above. A remote
    # photo source (e.g. Google Photos) was explicitly *not* built in
    # this version — see the feature doc's "Provider decision" for why,
    # verified rather than assumed: Google's own March 2025 Library API
    # restriction now limits third-party apps to only their own
    # app-created content, not the user's actual library, making it
    # non-viable for this feature's obvious use case anyway.
    photo_frame_directory: str | None = None
    photo_frame_slide_seconds: float = Field(default=8.0, ge=1.0, le=300.0)
    photo_frame_max_photos: int = Field(default=200, ge=1, le=1000)

    # Sandboxed file manager (docs/features/035_File_Manager.md) — browse/
    # upload/delete files under a single operator-chosen directory.
    # `file_manager_root` is env-only, deliberately not DB-overridable —
    # same tier as `photo_frame_directory`: a filesystem path is a
    # property of *this specific machine running the backend*
    # (deployment topology), not a household preference entered through
    # a web form. `None` (default) means the feature is disabled:
    # GET /api/v1/files/status reports that, every other /api/v1/files
    # route returns 503. `file_manager_max_upload_bytes` bounds a single
    # upload (default 25 MiB — generous for household documents/photos,
    # small enough that a Raspberry Pi's SD card can't be trivially
    # filled by a handful of requests); `file_manager_max_list_entries`
    # bounds a single directory listing response, the same tier as
    # `photo_frame_max_photos`/`youtube_max_results`.
    file_manager_root: str | None = None
    file_manager_max_upload_bytes: int = Field(
        default=25 * 1024 * 1024, ge=1, le=1024 * 1024 * 1024
    )
    file_manager_max_list_entries: int = Field(default=1000, ge=1, le=10000)

    # Home Assistant integration (docs/features/041_Home_Assistant.md) —
    # the first real plugin (plugins/home-assistant/), consuming a
    # self-hosted Home Assistant instance's REST API. `homeassistant_base_url`
    # is DB-overridable (see domain/settings.py), the same personal/
    # deployment-choice tier as weather_location/google_calendar_ics_url
    # above. `None` (the only sensible default) means the integration is
    # disabled. The long-lived access token that pairs with it is a
    # Secret (SecretsService), never a Setting or env var here — see
    # plugins/home-assistant/router.py; there is deliberately no env var
    # for it, same reasoning weather_api_key's absence above documents.
    # `homeassistant_max_entities`/`homeassistant_timeout_seconds` are
    # env-only deployment knobs, the same tier as
    # file_manager_max_list_entries/weather_timeout_seconds.
    homeassistant_base_url: str | None = None
    homeassistant_max_entities: int = Field(default=100, ge=1, le=1000)
    homeassistant_timeout_seconds: float = Field(default=10.0, ge=1.0, le=30.0)

    # Admin panel (docs/features/048_Admin_Panel.md) — a minimal, single-
    # shared-credential gate protecting only the new /api/v1/admin/*
    # surface, not the whole app (see that doc's own "Auth scope
    # decision"). `admin_password` is env-only, deliberately never DB-
    # overridable — same tier as `secret_encryption_key`: the credential
    # that protects an admin surface can't itself live in a place that
    # surface would otherwise let an authenticated admin edit. `None`
    # (default) means the admin panel is entirely disabled:
    # GET /api/v1/admin/auth/status reports that, every other
    # /api/v1/admin route fails soft (503/401). `admin_session_ttl_seconds`
    # bounds how long a session survives (sliding expiry, extended on each
    # authenticated request) before requiring the password again.
    admin_password: str | None = None
    admin_session_ttl_seconds: int = Field(default=43200, ge=60, le=604800)

    # Rate limiting for the admin login endpoint specifically
    # (040_Web_App) — the one surface docs/architecture/06_SECURITY.md's
    # own "What this does not cover" flagged as brute-forceable. Env-only,
    # same tier as `admin_session_ttl_seconds`: an infra-level knob, not a
    # per-household preference. At most `admin_login_rate_limit_max_attempts`
    # attempts per `admin_login_rate_limit_window_seconds`, per client IP.
    admin_login_rate_limit_max_attempts: int = Field(default=10, ge=1, le=1000)
    admin_login_rate_limit_window_seconds: float = Field(default=60.0, ge=1.0, le=3600.0)

    # Full-instance backup/restore (docs/features/036_Backup_Restore.md),
    # mounted under the same admin-session-gated /api/v1/admin surface as
    # everything else above — not a separate auth tier. Env-only, same
    # "infra-level knob" tier as `file_manager_max_upload_bytes`, just a
    # larger ceiling since a backup archive bundles the whole SQLite
    # database plus every file under `file_manager_root`, not one upload
    # at a time (default 500 MiB — generous for a household deployment,
    # still bounded so a malicious/corrupt upload can't exhaust memory
    # via `_read_capped`'s same chunked-read enforcement `files.py`'s own
    # upload endpoint already established).
    backup_max_archive_bytes: int = Field(
        default=500 * 1024 * 1024, ge=1, le=10 * 1024 * 1024 * 1024
    )

    # Household user profiles (037_User_Profiles) — real per-account
    # sessions, a separate credential model from `admin_password` above
    # (see that feature's own "Architecture decision" for why the two
    # stay distinct while sharing the same underlying session mechanism,
    # app/core/sessions.py's InMemorySessionStore). Longer default than
    # `admin_session_ttl_seconds` (7 days vs. 12 hours) — a household
    # member's own dashboard profile is meant to stay signed in like a
    # personal device, not require re-authenticating every session the
    # way an operator's admin access reasonably should.
    user_session_ttl_seconds: int = Field(default=604800, ge=60, le=2592000)

    plugins_dir: str = "../plugins"
    # Comma-separated allow-list of plugin slugs. Empty/unset means "every
    # discovered plugin is enabled" — deliberately not deny-by-default like
    # CORS_ORIGINS, since reaching PLUGINS_DIR already requires deployment
    # access. See 05_PLUGIN_SDK.md's "Enabling / disabling".
    enabled_plugins: str = ""

    @field_validator("app_name", "tts_voice")
    @classmethod
    def _not_blank(cls, value: str, info: ValidationInfo) -> str:
        return validate_short_text(value, info.field_name or "value")

    @field_validator("wake_word")
    @classmethod
    def _wake_word_not_blank_when_set(cls, value: str | None) -> str | None:
        return validate_short_text(value, "wake_word") if value is not None else None

    @field_validator("search_provider_url")
    @classmethod
    def _search_provider_url_not_blank_when_set(cls, value: str | None) -> str | None:
        return (
            validate_short_text(value, "search_provider_url", max_length=500)
            if value is not None
            else None
        )

    @field_validator("google_calendar_ics_url")
    @classmethod
    def _google_calendar_ics_url_not_blank_when_set(cls, value: str | None) -> str | None:
        return (
            validate_short_text(value, "google_calendar_ics_url", max_length=500)
            if value is not None
            else None
        )

    @field_validator("weather_location")
    @classmethod
    def _weather_location_not_blank_when_set(cls, value: str | None) -> str | None:
        return (
            validate_short_text(value, "weather_location", max_length=200)
            if value is not None
            else None
        )

    @field_validator("homeassistant_base_url")
    @classmethod
    def _homeassistant_base_url_not_blank_when_set(cls, value: str | None) -> str | None:
        return (
            validate_short_text(value, "homeassistant_base_url", max_length=500)
            if value is not None
            else None
        )

    @field_validator("news_feed_url")
    @classmethod
    def _news_feed_url_not_blank_when_set(cls, value: str | None) -> str | None:
        return (
            validate_short_text(value, "news_feed_url", max_length=500)
            if value is not None
            else None
        )

    @field_validator("spotify_redirect_uri")
    @classmethod
    def _spotify_redirect_uri_not_blank_when_set(cls, value: str | None) -> str | None:
        return (
            validate_short_text(value, "spotify_redirect_uri", max_length=500)
            if value is not None
            else None
        )

    @field_validator("spotify_frontend_redirect_url")
    @classmethod
    def _spotify_frontend_redirect_url_not_blank(cls, value: str) -> str:
        return validate_short_text(value, "spotify_frontend_redirect_url", max_length=500)

    @field_validator("photo_frame_directory")
    @classmethod
    def _photo_frame_directory_not_blank_when_set(cls, value: str | None) -> str | None:
        return (
            validate_short_text(value, "photo_frame_directory", max_length=500)
            if value is not None
            else None
        )

    @field_validator("file_manager_root")
    @classmethod
    def _file_manager_root_not_blank_when_set(cls, value: str | None) -> str | None:
        return (
            validate_short_text(value, "file_manager_root", max_length=500)
            if value is not None
            else None
        )

    @field_validator("admin_password")
    @classmethod
    def _admin_password_not_blank_when_set(cls, value: str | None) -> str | None:
        return (
            validate_short_text(value, "admin_password", max_length=200)
            if value is not None
            else None
        )

    @field_validator("secret_encryption_key")
    @classmethod
    def _secret_encryption_key_not_blank_when_set(cls, value: str | None) -> str | None:
        # Deliberately not validated as a real Fernet key here — that
        # would require importing `cryptography` into this module, unlike
        # every other adapter-specific dependency in this app (see
        # app/core/secrets/fernet_encryptor.py's own docstring). A
        # malformed key still fails fast, just one layer out: constructing
        # `FernetEncryptor` in app/main.py catches the resulting
        # `EncryptionError` and logs a warning, leaving secret storage
        # unavailable rather than crashing app startup — the same
        # fail-soft posture every other optional integration here has.
        return (
            validate_short_text(value, "secret_encryption_key", max_length=200)
            if value is not None
            else None
        )

    @field_validator("default_language")
    @classmethod
    def _valid_language_tag(cls, value: str) -> str:
        return validate_language_tag(value, "default_language")

    @model_validator(mode="after")
    def _production_must_not_run_with_debug(self) -> "Settings":
        if self.app_env is Environment.PRODUCTION and self.debug:
            raise ValueError(
                "debug must be false when app_env is 'production' "
                "(see docs/architecture/06_SECURITY.md)"
            )
        return self

    @property
    def cors_origins_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def enabled_plugins_set(self) -> set[str] | None:
        """`None` means "all discovered plugins enabled" (the default) —
        see docs/architecture/05_PLUGIN_SDK.md's "Enabling / disabling"."""
        if not self.enabled_plugins.strip():
            return None
        return {slug.strip() for slug in self.enabled_plugins.split(",") if slug.strip()}


@lru_cache
def get_settings() -> Settings:
    return Settings()
