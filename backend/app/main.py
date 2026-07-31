"""FastAPI application factory and entrypoint (`uvicorn app.main:app`)."""

import logging
from collections.abc import AsyncIterator, Callable
from contextlib import AbstractContextManager, asynccontextmanager, contextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session
from starlette.middleware.gzip import GZipMiddleware

from app.api.v1.router import api_router
from app.core.alarms.runtime import AlarmRuntime
from app.core.calendar.ics_provider import IcsCalendarProvider
from app.core.config import get_settings
from app.core.files.local_directory_provider import LocalDirectoryFileProvider
from app.core.intent.runtime import IntentRouterRuntime
from app.core.logging import configure_logging
from app.core.metrics import MetricsCollector
from app.core.news.rss_provider import RssNewsProvider
from app.core.notifications.alarm_sink import AlarmNotificationSink
from app.core.notifications.broadcaster import NotificationBroadcaster
from app.core.notifications.notification_center_sink import NotificationCenterSink
from app.core.photos.local_directory_provider import LocalDirectoryPhotoProvider
from app.core.plugins import DiscoveredPlugin, discover_plugins, register_plugins
from app.core.rate_limit import RateLimiter
from app.core.reminders.runtime import ReminderRuntime
from app.core.request_logging import RequestLoggingMiddleware
from app.core.scheduler import scheduler
from app.core.search.searxng_provider import SearxngSearchProvider
from app.core.secrets.fernet_encryptor import FernetEncryptor
from app.core.security_headers import SecurityHeadersMiddleware
from app.core.sessions import InMemorySessionStore
from app.core.spotify.spotify_provider import SpotifyApiProvider
from app.core.voice.conversation import ConversationRuntime
from app.core.voice.runtime import WakeWordRuntime
from app.core.voice.stt_runtime import SttRuntime
from app.core.voice.tts_runtime import TtsRuntime
from app.core.weather.openweathermap_provider import OpenWeatherMapProvider
from app.core.youtube.youtube_data_api_provider import YouTubeDataApiProvider
from app.db.session import engine, get_db, sqlite_db_path
from app.domain.secrets import EncryptionError, Encryptor
from app.domain.shopping import ShoppingItem
from app.repositories.settings_repository import SettingsRepository
from app.repositories.shopping_item_repository import ShoppingItemRepository
from app.services.admin_auth_service import AdminAuthService
from app.services.backup_service import BackupService
from app.services.builtin_intents import register_builtin_intents
from app.services.calendar_service import CalendarService
from app.services.file_manager_service import FileManagerService
from app.services.health_service import HealthService
from app.services.intent_router_service import IntentRouterService
from app.services.log_service import LogService
from app.services.news_service import NewsService
from app.services.photo_service import PhotoService
from app.services.search_service import SearchService
from app.services.session_memory_service import SessionMemoryService
from app.services.settings_service import SettingsService
from app.services.shopping_list_service import ShoppingListService
from app.services.spotify_service import SpotifyService
from app.services.weather_service import WeatherService
from app.services.youtube_service import YouTubeService

logger = logging.getLogger(__name__)


def _make_app_name_resolver(app: FastAPI) -> Callable[[], str]:
    """Builds the callable `register_builtin_intents` uses for its
    "who are you" handler. Resolves `app_name` fresh on every call (not
    once at registration) via whatever `get_db` dependency is currently
    installed — same reasoning as `lifespan()`'s own settings resolution
    below: reads `app.dependency_overrides` at call time, not
    construction time, so it still respects test overrides installed
    after `create_app()` returns (see tests/conftest.py's
    make_test_client)."""

    def resolve() -> str:
        db_dependency = app.dependency_overrides.get(get_db, get_db)
        with contextmanager(db_dependency)() as db:
            return SettingsService(SettingsRepository(db)).get_effective_settings().app_name

    return resolve


def _make_search_service_resolver(app: FastAPI) -> Callable[[], SearchService]:
    """Builds the callable `register_builtin_intents` uses for its
    "search" handler. Unlike `_make_app_name_resolver`, `SearchService`
    has no DB-backed state to go stale — resolving it fresh via
    `app.state` at call time (rather than capturing a direct reference at
    registration time) is instead about test seams: it lets
    `tests/integration/test_search_api.py` swap `app.state.search_service`
    for one backed by a fake provider *after* `create_app()` has already
    registered this intent, and have the already-registered handler pick
    up that swap — the same "resolve fresh, don't cache" shape as
    `_make_app_name_resolver`, applied for a different reason."""

    def resolve() -> SearchService:
        search_service: SearchService = app.state.search_service
        return search_service

    return resolve


def _make_add_shopping_item_resolver(app: FastAPI) -> Callable[[str], ShoppingItem]:
    """Builds the callable `register_builtin_intents` uses for its
    "add to shopping list" handler (020_Shopping_List). Unlike
    `_make_search_service_resolver`, the shopping list has real DB-backed
    state, so there's no live `app.state` service to hand back — this
    performs the whole "open a session, create the item, close the
    session" operation per call, the same "resolve fresh via whatever
    get_db is currently installed" shape `_make_app_name_resolver` uses
    above, just returning a created domain object instead of a string."""

    def add(name: str) -> ShoppingItem:
        db_dependency = app.dependency_overrides.get(get_db, get_db)
        with contextmanager(db_dependency)() as db:
            return ShoppingListService(ShoppingItemRepository(db)).create_item(
                name=name, quantity=None
            )

    return add


def _make_db_session_factory(app: FastAPI) -> Callable[[], AbstractContextManager[Session]]:
    """Builds the callable `ReminderRuntime` uses to get a DB session for
    each scheduled sweep. Resolves the *currently installed* `get_db`
    dependency fresh on every call (not once at construction) — same
    reasoning as `_make_app_name_resolver` above: respects test overrides
    installed after `create_app()` returns, so a test can swap in an
    isolated in-memory database and have the reminders scheduler job use
    it too, not just HTTP requests."""

    def factory() -> AbstractContextManager[Session]:
        db_dependency = app.dependency_overrides.get(get_db, get_db)
        return contextmanager(db_dependency)()

    return factory


def _make_secret_encryptor_resolver(app: FastAPI) -> Callable[[], Encryptor | None]:
    """Builds the callable `Plugin.register_intents()` implementations use
    (`042_Device_Control`) to resolve the configured `Encryptor` for
    Secrets access outside an HTTP request. Reads `app.state.secret_encryptor`
    fresh on every call — the same "read `app.state` at call time, not
    registration time" shape `_make_search_service_resolver` above already
    established, so a test can swap the encryptor after `create_app()`
    returns (see tests/integration/test_home_assistant_plugin_api.py's own
    `_install_encryptor`) and have an already-registered intent handler
    pick up that swap."""

    def resolve() -> Encryptor | None:
        secret_encryptor: Encryptor | None = app.state.secret_encryptor
        return secret_encryptor

    return resolve


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    scheduler.start()
    plugins: list[DiscoveredPlugin] = getattr(app.state, "plugins", [])
    for item in plugins:
        if not item.enabled:
            continue
        try:
            await item.plugin.on_startup()
        except Exception:
            logger.exception("Plugin '%s' failed to start up", item.plugin.metadata.slug)

    wake_word_runtime: WakeWordRuntime = app.state.wake_word_runtime
    stt_runtime: SttRuntime = app.state.stt_runtime
    tts_runtime: TtsRuntime = app.state.tts_runtime
    conversation_runtime: ConversationRuntime = app.state.conversation_runtime
    notification_broadcaster: NotificationBroadcaster = app.state.notification_broadcaster
    intent_router_runtime: IntentRouterRuntime = app.state.intent_router_runtime
    reminder_runtime: ReminderRuntime = app.state.reminder_runtime
    alarm_runtime: AlarmRuntime = app.state.alarm_runtime
    try:
        # Resolve via whatever get_db dependency is currently installed
        # (respects test overrides — see tests/conftest.py's make_test_client
        # — rather than always hitting the real configured database).
        db_dependency = app.dependency_overrides.get(get_db, get_db)
        with contextmanager(db_dependency)() as db:
            effective_settings = SettingsService(SettingsRepository(db)).get_effective_settings()
    except Exception:
        logger.exception("Failed to resolve voice-pipeline settings; leaving all disabled")
        effective_settings = None

    try:
        wake_word_enabled = effective_settings.wake_word_enabled if effective_settings else False
        wake_word_model = (
            effective_settings.wake_word_model
            if effective_settings
            else get_settings().wake_word_model
        )
        wake_word_sensitivity = (
            effective_settings.wake_word_sensitivity
            if effective_settings
            else get_settings().wake_word_sensitivity
        )
        await wake_word_runtime.start(
            enabled=wake_word_enabled, model_name=wake_word_model, sensitivity=wake_word_sensitivity
        )
    except Exception:
        logger.exception("Wake-word runtime failed to start")

    try:
        stt_enabled = effective_settings.stt_enabled if effective_settings else False
        stt_model = effective_settings.stt_model if effective_settings else get_settings().stt_model
        stt_language = (
            effective_settings.default_language
            if effective_settings
            else get_settings().default_language
        )
        await stt_runtime.start(enabled=stt_enabled, model_name=stt_model, language=stt_language)
    except Exception:
        logger.exception("STT runtime failed to start")

    try:
        tts_enabled = effective_settings.tts_enabled if effective_settings else False
        tts_voice = effective_settings.tts_voice if effective_settings else get_settings().tts_voice
        await tts_runtime.start(enabled=tts_enabled, voice=tts_voice)
    except Exception:
        logger.exception("TTS runtime failed to start")

    try:
        await conversation_runtime.start()
    except Exception:
        logger.exception("Conversation runtime failed to start")

    try:
        # 052c: only starts the shared ConnectionRegistry's heartbeat sweep
        # (see app/core/ws_registry.py) — no event-bus subscription, unlike
        # conversation_runtime.start() above.
        await notification_broadcaster.start()
    except Exception:
        logger.exception("Notification broadcaster failed to start")

    try:
        await intent_router_runtime.start()
    except Exception:
        logger.exception("Intent router runtime failed to start")

    try:
        # The scheduler's first real job (017_Reminders) — registered
        # last, after everything else has had a chance to start, since it
        # depends only on the scheduler (started at the very top of this
        # function) and the DB, not on any of the voice/intent runtimes.
        await reminder_runtime.start()
    except Exception:
        logger.exception("Reminder runtime failed to start")

    try:
        # The scheduler's second recurring job (018_Alarms) — same
        # reasoning as reminder_runtime.start() above: depends only on
        # the scheduler and the DB, registered last.
        await alarm_runtime.start()
    except Exception:
        logger.exception("Alarm runtime failed to start")

    try:
        yield
    finally:
        for item in plugins:
            if not item.enabled:
                continue
            try:
                await item.plugin.on_shutdown()
            except Exception:
                logger.exception("Plugin '%s' failed to shut down", item.plugin.metadata.slug)
        try:
            # Stopped before the scheduler itself shuts down (see below),
            # same "nothing depends on this, stop it first" reasoning as
            # intent_router_runtime's own comment just below.
            await alarm_runtime.stop()
        except Exception:
            logger.exception("Alarm runtime failed to stop")
        try:
            await reminder_runtime.stop()
        except Exception:
            logger.exception("Reminder runtime failed to stop")
        try:
            # Stopped first, alongside conversation_runtime: both are pure
            # consumers of the wake-word/STT event buses (same reasoning
            # 013 documented for stopping TTS before STT/wake-word —
            # nothing depends on either of these runtimes).
            await intent_router_runtime.stop()
        except Exception:
            logger.exception("Intent router runtime failed to stop")
        try:
            await conversation_runtime.stop()
        except Exception:
            logger.exception("Conversation runtime failed to stop")
        try:
            await notification_broadcaster.stop()
        except Exception:
            logger.exception("Notification broadcaster failed to stop")
        try:
            await tts_runtime.stop()
        except Exception:
            logger.exception("TTS runtime failed to stop")
        try:
            await stt_runtime.stop()
        except Exception:
            logger.exception("STT runtime failed to stop")
        try:
            await wake_word_runtime.stop()
        except Exception:
            logger.exception("Wake-word runtime failed to stop")
        scheduler.shutdown()


def create_app() -> FastAPI:
    configure_logging()
    settings = get_settings()

    app = FastAPI(title=settings.app_name, debug=settings.debug, lifespan=lifespan)

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    # 038_Mobile_API: transparent response compression — every existing
    # client (the dashboard, and a future mobile one) already sends
    # `Accept-Encoding: gzip` automatically and decodes it without any
    # client-side code change; this is purely a "smaller payload over a
    # constrained mobile connection" win. Added after CORSMiddleware
    # (Starlette applies the most-recently-added middleware outermost),
    # so the CORS headers CORSMiddleware sets are already present on the
    # response by the time GZip compresses it. `minimum_size` skips
    # compressing anything small enough that gzip's own overhead would
    # make the response bigger, not smaller.
    app.add_middleware(GZipMiddleware, minimum_size=500)
    # 040_Web_App: baseline security response headers (X-Content-Type-
    # Options, X-Frame-Options, Referrer-Policy, Permissions-Policy) on
    # every response — see app/core/security_headers.py's own module
    # docstring for what's deliberately excluded (HSTS, CSP) and why.
    # Order relative to CORS/GZip doesn't matter here (header-only,
    # doesn't touch the body); added last for the same "most recently
    # added wraps everything" reasoning GZipMiddleware's own comment above
    # already established.
    app.add_middleware(SecurityHeadersMiddleware)
    # 044_Monitoring: constructed before the middleware below so it can be
    # passed in directly (dependency injection, not a later app.state
    # reach-in from inside the middleware) — also stored on app.state so
    # GET /api/v1/admin/metrics can read the same instance.
    metrics_collector = MetricsCollector()
    app.state.metrics_collector = metrics_collector

    # 043_Logging: one structured access-log line per request (method,
    # path, status, duration) plus a per-request id every other log line
    # emitted while handling it also picks up (see
    # app/core/request_logging.py's own docstring for why this isn't a
    # parallel logging path). Added last so it's the outermost layer —
    # the same "most recently added wraps everything" reasoning
    # GZipMiddleware/SecurityHeadersMiddleware's own comments above
    # already established — so its duration measurement covers the full
    # request, including CORS/GZip/security-header processing, and an
    # exception raised by any of those still gets logged with a request id.
    # 044_Monitoring extends it to also feed metrics_collector — see that
    # middleware's own docstring.
    app.add_middleware(RequestLoggingMiddleware, metrics_collector=metrics_collector)

    app.include_router(api_router, prefix=settings.api_v1_prefix)

    discovered_plugins = discover_plugins(Path(settings.plugins_dir), settings.enabled_plugins_set)
    register_plugins(app, discovered_plugins, settings.api_v1_prefix)

    # No DB access here — dependency overrides (see tests/conftest.py) aren't
    # installed until after create_app() returns, so the DB-backed
    # wake_word_enabled/wake_word_model/wake_word_sensitivity/stt_enabled/
    # stt_model/default_language/tts_enabled/tts_voice settings are resolved
    # later, in lifespan(). Constructing these runtimes needs no DB and is
    # always safe.
    app.state.wake_word_runtime = WakeWordRuntime(
        preroll_seconds=settings.wake_word_preroll_seconds,
        audio_device=settings.voice_audio_device,
    )
    app.state.stt_runtime = SttRuntime(
        utterance_seconds=settings.stt_utterance_seconds,
        audio_device=settings.voice_audio_device,
    )
    app.state.tts_runtime = TtsRuntime(models_dir=settings.tts_models_dir)
    app.state.conversation_runtime = ConversationRuntime(
        heartbeat_interval_seconds=settings.ws_heartbeat_interval_seconds
    )

    # Short-term conversational memory (016_Session_Memory). No lifecycle to
    # start/stop — no background task, no event-bus subscription of its
    # own — it's a passive collaborator IntentRouterService.route() calls
    # into synchronously, so there's nothing to wire into lifespan() the
    # way the voice/intent runtimes above are.
    session_memory_service = SessionMemoryService(
        max_turns=settings.session_memory_max_turns,
        ttl_seconds=settings.session_memory_ttl_seconds,
    )
    app.state.session_memory_service = session_memory_service

    # Web search (034_Search). No lifecycle to start/stop, same reasoning
    # as session_memory_service above — a plain request/response HTTP call
    # via httpx, not a background task or event-bus subscriber. `None`
    # provider (the default, unconfigured) means search stays disabled;
    # search_service.available reports that without any network call.
    search_provider = (
        SearxngSearchProvider(
            base_url=settings.search_provider_url,
            timeout_seconds=settings.search_timeout_seconds,
        )
        if settings.search_provider_url
        else None
    )
    app.state.search_service = SearchService(
        search_provider, max_results=settings.search_max_results
    )

    # Read-only Google Calendar integration (022_Google_Calendar). Same
    # "no lifecycle to start/stop" reasoning as search_service above — a
    # plain request/response HTTP fetch, no background task or event-bus
    # subscription. The provider itself carries no URL (unlike
    # SearxngSearchProvider's fixed base_url): a calendar feed URL is a
    # per-household, DB-overridable Setting that can change at runtime,
    # resolved fresh per request by app/api/v1/endpoints/calendar.py and
    # passed into CalendarService.get_upcoming_events() at call time —
    # see app/services/calendar_service.py's own docstring.
    app.state.calendar_service = CalendarService(
        IcsCalendarProvider(timeout_seconds=settings.calendar_timeout_seconds),
        lookahead_days=settings.calendar_lookahead_days,
        max_events=settings.calendar_max_events,
    )

    # Secrets management (groundwork for Phase 5 — see
    # docs/architecture/06_SECURITY.md's "Secrets management" section).
    # `None` (unset SECRET_ENCRYPTION_KEY, or an invalid one) means secret
    # storage stays unavailable — same fail-soft posture as every other
    # optional integration constructed in this function, never a startup
    # crash. Stored on `app.state` (not constructed inside
    # get_secrets_service itself) so it's built exactly once — cheap and
    # stateless, safe to share across every request, the same reasoning
    # already applied to calendar_service's own IcsCalendarProvider above.
    secret_encryptor: Encryptor | None = None
    if settings.secret_encryption_key:
        try:
            secret_encryptor = FernetEncryptor(settings.secret_encryption_key)
        except EncryptionError:
            logger.exception("SECRET_ENCRYPTION_KEY is invalid; secret storage will be unavailable")
    app.state.secret_encryptor = secret_encryptor

    # Weather (023_Weather). Same "no lifecycle to start/stop" reasoning
    # as search_service/calendar_service above — a plain request/response
    # HTTP fetch, no background task or event-bus subscription. The
    # provider carries no location/API key of its own (unlike
    # SearxngSearchProvider's fixed base_url) — weather_location is a
    # per-household, DB-overridable Setting and the API key is a Secret,
    # both resolved fresh per request by
    # app/api/v1/endpoints/weather.py and passed into
    # WeatherService.get_weather() at call time, mirroring
    # CalendarService's own ics_url split exactly.
    app.state.weather_service = WeatherService(
        OpenWeatherMapProvider(timeout_seconds=settings.weather_timeout_seconds),
        forecast_periods=settings.weather_forecast_periods,
    )

    # News (024_News). Same "no lifecycle to start/stop" reasoning as
    # calendar_service/weather_service above. news_feed_url is a
    # per-household, DB-overridable Setting (no paired Secret — a feed
    # URL alone isn't a credential), resolved fresh per request by
    # app/api/v1/endpoints/news.py and passed into
    # NewsService.get_headlines() at call time, mirroring
    # CalendarService's own ics_url split exactly.
    app.state.news_service = NewsService(
        RssNewsProvider(timeout_seconds=settings.news_timeout_seconds),
        max_headlines=settings.news_max_headlines,
    )

    # Spotify playback control (025_Spotify) — the app's first OAuth
    # integration. Unlike search_service/calendar_service/weather_service/
    # news_service above, this *is* a stateful singleton (holds an
    # in-memory, short-lived OAuth `state` nonce between
    # /spotify/authorize and /spotify/callback — see
    # app/services/spotify_service.py's own docstring for why that's
    # safe as a per-process, single-household concern). All three
    # credentials (client ID, client secret, refresh token) are Secrets,
    # resolved fresh per request by app/api/v1/endpoints/spotify.py, not
    # held here. `spotify_redirect_uri` is `None` unless an operator sets
    # it — SpotifyService.get_authorize_url() reports "not configured"
    # rather than building a broken redirect.
    app.state.spotify_service = SpotifyService(
        SpotifyApiProvider(timeout_seconds=settings.spotify_timeout_seconds),
        redirect_uri=settings.spotify_redirect_uri,
    )
    app.state.spotify_frontend_redirect_url = settings.spotify_frontend_redirect_url

    # YouTube search (026_YouTube). Same "no lifecycle to start/stop"
    # reasoning as weather_service/news_service above — a plain
    # request/response HTTP fetch, no background task or event-bus
    # subscription. The provider carries no API key of its own — it's a
    # Secret, resolved fresh per request by
    # app/api/v1/endpoints/youtube.py and passed into
    # YouTubeService.search() at call time, mirroring WeatherService's
    # own api_key split exactly. No paired Setting exists at all (unlike
    # weather_location) — the query itself is per-request input.
    app.state.youtube_service = YouTubeService(
        YouTubeDataApiProvider(timeout_seconds=settings.youtube_timeout_seconds),
        max_results=settings.youtube_max_results,
    )

    # Photo Frame slideshow (027_Photo_Frame). Same "no lifecycle to
    # start/stop" reasoning as search_service/youtube_service above — a
    # plain filesystem read, no background task or event-bus
    # subscription. Unlike every other Phase 5 provider, the directory
    # path is env-only (not DB/Secret-backed), so it's read once here
    # rather than resolved fresh per request — the same reasoning
    # SearxngSearchProvider's fixed base_url already established for
    # itself. `None` (unset PHOTO_FRAME_DIRECTORY) means no provider is
    # constructed at all; PhotoService.available reports that without
    # touching the filesystem.
    photo_provider = (
        LocalDirectoryPhotoProvider(settings.photo_frame_directory)
        if settings.photo_frame_directory
        else None
    )
    app.state.photo_service = PhotoService(
        photo_provider, max_photos=settings.photo_frame_max_photos
    )

    # Sandboxed file manager (035_File_Manager). Same "no lifecycle to
    # start/stop, env-only directory read once here" reasoning as
    # photo_service immediately above — `None` (unset FILE_MANAGER_ROOT)
    # means no provider is constructed at all; FileManagerService.available
    # reports that without touching the filesystem.
    file_manager_provider = (
        LocalDirectoryFileProvider(settings.file_manager_root)
        if settings.file_manager_root
        else None
    )
    app.state.file_manager_service = FileManagerService(
        file_manager_provider,
        max_upload_bytes=settings.file_manager_max_upload_bytes,
        max_list_entries=settings.file_manager_max_list_entries,
    )

    # Full-instance backup/restore (036_Backup_Restore) — always
    # constructed (unlike file_manager_service/photo_service, there's no
    # "unconfigured" state here: the SQLite database always exists).
    # `file_manager_root` is `None` when 035 itself isn't configured, in
    # which case a backup simply contains no `files/` entries and a
    # restore leaves the (nonexistent) sandbox untouched — the same
    # "optional/disableable" posture every other feature in this app
    # already established, just expressed as "less in the archive"
    # rather than "the whole feature is unavailable". `engine.dispose`
    # (not a bound method captured elsewhere) is passed directly so a
    # restore always disposes of *this* process's actual connection
    # pool, never a stale reference.
    app.state.backup_service = BackupService(
        database_url=settings.database_url,
        file_manager_root=Path(settings.file_manager_root) if settings.file_manager_root else None,
        dispose_engine=engine.dispose,
    )

    # 043_Logging: reads/parses the same rotating file configure_logging()
    # (called at the top of this function) writes to — always constructed,
    # same "no unconfigured state" posture as backup_service above (the
    # log file always exists once logging is configured).
    app.state.log_service = LogService(log_file_path=Path(settings.log_dir) / "backend.log")

    # 044_Monitoring: backs GET /api/v1/health/detailed. Disk usage is
    # checked against the directory holding the live SQLite file (the
    # same path `sqlite_db_path()` already resolves for
    # BackupService/log rotation) — the single most representative
    # location for "is this Pi's storage running low," since every
    # persisted feature in this app (DB, logs, uploaded files under
    # `file_manager_root`) lives on the same volume in every deployment
    # target this app supports (native, Docker, Pi). Falls back to the
    # working directory if `database_url` somehow isn't SQLite (not a
    # real deployment shape today, but `sqlite_db_path()` itself already
    # returns `None` in that case, so this mirrors its own contract
    # rather than assuming SQLite unconditionally).
    _db_file_path = sqlite_db_path(settings.database_url)
    app.state.health_service = HealthService(
        scheduler=scheduler,
        disk_path=(_db_file_path.parent if _db_file_path else Path(".")),
        min_disk_free_percent=settings.health_min_disk_free_percent,
    )

    # Admin panel auth (048_Admin_Panel) — a single in-memory session
    # store, same "no lifecycle to start/stop, cheap to construct once"
    # reasoning as every other stateful singleton above. `admin_password`
    # unset means `AdminAuthService.available` is `False` and the admin
    # panel is entirely disabled — see that service's own docstring.
    app.state.admin_auth_service = AdminAuthService(
        settings.admin_password,
        session_ttl_seconds=settings.admin_session_ttl_seconds,
    )

    # Admin login rate limiting (040_Web_App) — see
    # app/api/v1/endpoints/admin.py's own module docstring and
    # app/core/rate_limit.py for the full reasoning. Cheap to construct
    # once, no lifecycle to start/stop, same tier as admin_auth_service
    # immediately above.
    app.state.admin_login_rate_limiter = RateLimiter(
        max_requests=settings.admin_login_rate_limit_max_attempts,
        window_seconds=settings.admin_login_rate_limit_window_seconds,
    )

    # Household user profiles (037_User_Profiles) — a second, in-memory
    # session store (payload: the logged-in user's id), same mechanism
    # as admin_auth_service above (app/core/sessions.py's
    # InMemorySessionStore) but a separate instance/namespace: a user
    # session and an admin session are deliberately different credential
    # models (see that feature's own "Architecture decision"). Always
    # constructed (unlike admin_auth_service, there's no "unconfigured"
    # state — household accounts are DB-backed, not gated by an env var;
    # POST /api/v1/users is the open bootstrap path for the first
    # profile). UserAuthService itself is constructed fresh per-request
    # (see app/api/v1/deps.py's get_user_auth_service) around this one
    # long-lived store.
    app.state.user_session_store = InMemorySessionStore[int](
        ttl_seconds=settings.user_session_ttl_seconds
    )

    # Registration only stores callables — no DB access happens here either,
    # just like the runtimes above. `get_app_name` is resolved fresh on each
    # "who are you" utterance instead (see _make_app_name_resolver);
    # `get_search_service` similarly resolves fresh via app.state (see
    # _make_search_service_resolver); `add_shopping_item` opens and closes
    # its own DB session per call (see _make_add_shopping_item_resolver,
    # 020_Shopping_List).
    intent_router_service = IntentRouterService(session_memory=session_memory_service)
    register_builtin_intents(
        intent_router_service,
        get_app_name=_make_app_name_resolver(app),
        get_search_service=_make_search_service_resolver(app),
        add_shopping_item=_make_add_shopping_item_resolver(app),
    )
    app.state.intent_router_service = intent_router_service
    app.state.intent_router_runtime = IntentRouterRuntime(service=intent_router_service)

    # 042_Device_Control: give every *enabled* plugin a chance to
    # contribute its own intent-router handlers, the same optional-
    # contribution shape `register_plugins()` already applies to
    # `router()` above (a plugin with no `register_intents()` override
    # is a safe no-op — see `Plugin.register_intents()`'s own docstring).
    # Fail-soft per plugin, same philosophy as the `on_startup()` loop in
    # `lifespan()` below — one plugin's broken intent registration must
    # not stop the assistant (or any other plugin) from starting.
    for discovered_plugin in discovered_plugins:
        if not discovered_plugin.enabled:
            continue
        try:
            discovered_plugin.plugin.register_intents(
                intent_router_service.register,
                make_db_session=_make_db_session_factory(app),
                get_secret_encryptor=_make_secret_encryptor_resolver(app),
            )
        except Exception:
            logger.exception(
                "Plugin '%s' failed to register intents",
                discovered_plugin.plugin.metadata.slug,
            )

    # In-app notification center (029_Notifications) — the real
    # NotificationSink implementation reminders/alarms below now use
    # instead of their original LoggingNotificationSink stand-in.
    # `notification_broadcaster` is a stateful singleton (holds the set of
    # currently-connected /ws/notifications clients, same reasoning
    # app.state.conversation_runtime already established for its own
    # connection set) — stored on app.state so
    # app/api/v1/endpoints/notifications.py's WebSocket route can reach
    # it too, not just the sink below.
    notification_broadcaster = NotificationBroadcaster(
        heartbeat_interval_seconds=settings.ws_heartbeat_interval_seconds
    )
    app.state.notification_broadcaster = notification_broadcaster
    notification_center_sink = NotificationCenterSink(
        get_db_session=_make_db_session_factory(app),
        broadcaster=notification_broadcaster,
        history_limit=settings.notification_history_limit,
    )

    # Reminders (017_Reminders) — the scheduler's first real job. No DB
    # access here, same as every other runtime above; the due-check sweep
    # resolves a fresh session per tick via _make_db_session_factory, not
    # at construction time.
    app.state.reminder_runtime = ReminderRuntime(
        scheduler=scheduler,
        get_db_session=_make_db_session_factory(app),
        notification_sink=notification_center_sink,
        check_interval_seconds=settings.reminder_check_interval_seconds,
    )

    # Alarms (018_Alarms) — the scheduler's second recurring job, sharing
    # the same scheduler instance and NotificationSink interface as
    # reminders above (per this feature's own scope instruction), but
    # with a dedicated, louder-delivery sink (AlarmNotificationSink) that
    # wraps notification_center_sink above (so an alarm still shows up in
    # the in-app notification center) and adds a spoken announcement on
    # top, built on the already-constructed tts_runtime — see
    # app/core/notifications/alarm_sink.py.
    app.state.alarm_runtime = AlarmRuntime(
        scheduler=scheduler,
        get_db_session=_make_db_session_factory(app),
        notification_sink=AlarmNotificationSink(
            sink=notification_center_sink,
            tts_runtime=app.state.tts_runtime,
            audio_device=settings.voice_audio_device,
        ),
        check_interval_seconds=settings.alarm_check_interval_seconds,
        grace_period_seconds=settings.alarm_grace_period_seconds,
    )

    return app


app = create_app()
