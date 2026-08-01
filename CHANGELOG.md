# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added

- Phase 1 architecture review + migration plan for cloud-native voice
  endpoints (`052_Cloud_Voice_Endpoints`) — an enterprise-architecture-
  review-style planning exercise, requested directly by the user. No
  runtime component yet; documents the target architecture (a frontend
  `VoiceEndpoint`/`VoiceSessionClient` pair, server-side
  `SpeechProvider`/`WakeWordProvider` Protocols, a per-connection
  `VoiceSessionManager` for optional private sessions alongside — never
  replacing — the existing global household broadcast), a 9-part
  sub-feature breakdown, and a phased implementation plan. See
  `docs/features/052_Cloud_Voice_Endpoints.md`.
  - Phase 2 (`052a`+`052b`) also shipped: `SpeechProvider`/
    `WakeWordProvider` Protocols extracted around the existing
    `SttEngine`/`WakeWordEngine` classes (zero behavior change — full
    `011`/`012` test suites pass unmodified), and a versioned
    capability-negotiation message contract documented in
    `docs/architecture/04_API_GUIDELINES.md` (spec only, no runtime
    consumer yet).
  - Phase 3 (`052c`) also shipped: a shared `ConnectionRegistry` primitive
    (`backend/app/core/ws_registry.py`) extracted from the previously
    byte-for-byte-duplicated connection management in `ConversationRuntime`
    and `NotificationBroadcaster` — both refactored onto it with zero
    assertion changes to their existing test suites. Adds a heartbeat
    sweep neither broadcaster had before (new `ws_heartbeat_interval_seconds`
    config, default 30s), bounding how long a silently-dead WebSocket
    connection can linger between real broadcasts. `NotificationBroadcaster`
    gained a `start()`/`stop()` lifecycle (previously had none) solely to
    own the heartbeat task.
  - `052d` also shipped: `VoiceSessionManager`
    (`backend/app/core/voice/session_manager.py`) plus its domain types
    (`backend/app/domain/voice_session.py`) — per-connection capability
    negotiation and transcription via `052a`'s `SpeechProvider`,
    deliberately kept separate from the global `wake_word_events`/
    `transcription_events` buses.
  - `052e`+`052f` wired everything up for real: `app/api/v1/deps.py`'s
    new `get_current_websocket_user` resolves the `chintu_user_session`
    cookie during the `/ws/conversation` WS handshake;
    `VoiceSessionManager.negotiate()` now genuinely grants
    `mode: "private"` only for an authenticated connection that requests
    it; the endpoint itself optionally parses an inbound
    `capability_report` and replies with `session_config` (a connection
    that never sends one gets exactly the pre-`052` behavior — proven by
    the full pre-existing WS test suites passing unmodified). Frontend:
    new `frontend-dashboard/src/voice/{voiceEndpoint,browserVoiceEndpoint,
    voiceSessionClient,capabilities}.ts` — `051_Browser_Wake_Word`'s
    `useBrowserWakeWord` is now a thin wrapper around a `BrowserVoiceEndpoint`
    implementing the new `VoiceEndpoint` interface (behavior-preserving
    extraction, proven by the complete pre-existing test suite passing
    unmodified), and `useConversation`'s existing WebSocket connection now
    sends a real capability report (`052g`'s real feature detection: `AudioWorklet`,
    WASM SIMD, `SharedArrayBuffer`, `MediaRecorder`, Opus) on connect and
    stores the negotiated `session_config`.
  - `052h`: a documented Android TV WebView compatibility review (no real
    device/emulator was available in this environment — see `BACKLOG.md`'s
    verification gaps).
  - `052i`: closing documentation — `04_API_GUIDELINES.md`,
    `06_SECURITY.md`, `07_DEPLOYMENT.md`, `05_PLUGIN_SDK.md` all updated.
  - **Known, honestly-flagged limitation carried through all of the
    above**: `session_config.mode` is negotiated and reported accurately
    (including real authenticated `"private"` grants), but no separate
    private-audio-delivery channel exists yet — every session's actual
    voice traffic still flows through the pre-existing global broadcast
    regardless of negotiated mode. Real per-session audio routing needs
    message types beyond this epic's own reviewed Phase 1 scope — tracked
    as a follow-up in `BACKLOG.md`, not silently unimplemented.

- Client-side (browser) wake-word detection (`051_Browser_Wake_Word`) —
  any browser tab showing the dashboard can now detect the wake word
  using its own microphone and start listening, not just the
  server/device the backend happens to run on. Reverses a prior explicit
  non-goal in `011_Wake_Word`/`014_Conversation_UI` ("no browser
  microphone access"), motivated by this app's own multi-client/
  cloud-hosting intent — a cloud or headless backend has no physical mic
  of its own.
  - New opt-in setting `browser_wake_word_enabled` (default `false` —
    the only voice on/off toggle that defaults off, since it uses the
    *viewer's* mic and downloads WASM+ONNX assets).
  - Runs the same openWakeWord ONNX detection pipeline
    (melspectrogram → embedding → classifier) client-side via
    `onnxruntime-web`, against the server's own model files (new
    `GET /api/v1/wake-word/models/{key}`), self-hosted WASM assets (no
    CDN dependency), forced single-threaded to avoid needing
    `COOP`/`COEP` headers that would risk breaking the embedded YouTube
    iframe/Spotify OAuth flow.
  - New `POST /api/v1/wake-word/trigger-client` (reports a local
    detection, `trigger: "browser"`) and `POST /api/v1/stt/transcribe`
    (uploads the captured utterance for transcription) — both feed the
    same event buses the existing conversation WebSocket already
    broadcasts from, so no changes were needed to
    `useConversation`/`ConversationPage.tsx`'s own state machine.
  - `Permissions-Policy`'s `microphone` directive changed from
    `microphone=()` to `microphone=(self)`, both backend
    (`security_headers.py`) and frontend (`nginx.conf`, 3 locations) —
    same-origin only, never a wildcard.
  - Backend: 25 new/modified tests. Frontend: 14 new/modified tests.
  - Along the way, corrected a stale claim in
    `docs/architecture/07_DEPLOYMENT.md` about where openWakeWord caches
    downloaded model files (inside the installed package itself, not
    `~/.openwakeword/models` as previously documented) and found/fixed
    several pre-existing voice-pipeline tests whose "extras aren't
    installed" assumption no longer held in this dev environment.

- Dependency-aware health checks and basic request/error-rate metrics,
  both surfaced in the Admin Panel (`044_Monitoring`) — builds directly
  on `043_Logging`'s `RequestLoggingMiddleware` rather than a second,
  parallel request-tracking mechanism.
  - New `GET /api/v1/health/detailed`: checks database reachability,
    scheduler liveness, and disk free space (the Pi-relevant check,
    `HEALTH_MIN_DISK_FREE_PERCENT`, default 10%), returning `503` when
    any is unhealthy — the conventional liveness/readiness split.
    `GET /api/v1/health` (the existing bare endpoint Docker's own
    `HEALTHCHECK` polls) is completely unchanged, still always `200`.
  - New `app/core/metrics.py`'s `MetricsCollector`, fed by
    `RequestLoggingMiddleware` on every request (success and exception
    paths alike) via constructor injection, not a second middleware.
    In-memory/process-lifetime only — lifetime counters plus a bounded
    60-second rolling window for "current" request/error rates.
    Surfaced admin-side via `GET /api/v1/admin/metrics`.
  - New Admin Panel "Monitoring" section: dependency-check status list
    plus a request-activity stat grid, with a "Refresh status" button.
  - **A real, pre-existing test-harness gap found and fixed, not caused
    by this feature but exposed by it**: this suite's `client` fixture
    never enters `TestClient` as an ASGI lifespan context manager, so
    `scheduler.start()` never actually ran in *any* test in the suite —
    the new scheduler health check was simply the first thing to ever
    assert against it. Fixed in `tests/conftest.py` alongside a second,
    unrelated override for the disk-space check (which otherwise
    reports the real development machine's own free-disk percentage).
  - Backend: 33 new tests (25 unit, 8 integration). Frontend: 5 new
    tests.

- Structured, centralized logging with request-ID tracing and an Admin
  Panel log viewer (`043_Logging`) — **closes `BACKLOG.md`'s "004
  Backend Core — remaining gaps" request-logging-middleware item**.
  Extends `app/core/logging.py` (present since Project Setup) rather
  than building a parallel logging path.
  - New `RequestLoggingMiddleware` (`app/core/request_logging.py`):
    logs one structured access-log line per request (method, path,
    status, duration) and, via a new `request_id_var` `ContextVar` +
    `_RequestIdFilter`, threads the same request id through every other
    log line emitted while handling that request, from any module or
    layer. Every response now carries an `X-Request-ID` header —
    generated server-side only, never trusted from an incoming request.
  - Rotation policy (5MB active file, 3 backups — ~20MB total cap,
    appropriate for a Raspberry Pi's limited SD-card storage) is
    unchanged in substance but now configurable
    (`LOG_MAX_BYTES`/`LOG_BACKUP_COUNT`) instead of hardcoded. Log
    timestamps are now UTC, matching this app's more common DB-timestamp
    convention.
  - The Admin Panel's own pre-existing "Logs" extension-point
    placeholder is now real: `GET /api/v1/admin/logs` (recent parsed
    entries, newest first, optional level filter) and `PATCH
    /api/v1/admin/logs/level` (change the running process's effective
    log level immediately — deliberately not persisted, reverting to
    the `LOG_LEVEL` env default on restart, the same in-memory/
    process-lifetime posture as `InMemorySessionStore`/`RateLimiter`).
    Both gated by the existing `048_Admin_Panel` `require_admin_session`
    dependency — no new auth mechanism.
  - `app/domain/logs.py`'s `parse_log_lines()` treats any line that
    doesn't match the log format (a `logger.exception()` traceback,
    which spans several raw lines) as a continuation of the previous
    entry's message rather than a malformed record — verified during
    manual QA against the developer's own real, messy, already-rotated
    log file, not just synthetic fixtures.
  - **A real test-isolation gap found and fixed, not silently worked
    around**: the first version of the new `tests/conftest.py`
    isolation fixture reused pytest's own per-test `tmp_path`, which
    collided with `tests/integration/test_files_api.py`'s own use of
    `tmp_path` directly as its `FILE_MANAGER_ROOT` — the `logs/`
    directory silently appeared in that test's exact directory-listing
    assertion. Caught by running the full suite (`10 failed` where only
    9 pre-existing, unrelated voice-env failures were expected), fixed
    by giving logging its own private tmp directory instead.
  - Backend: 43 new tests (26 unit, 17 integration). Frontend: 6 new
    tests.

- Household user profiles and real authentication (`037_User_Profiles`) —
  **resolves the repo-wide "add authentication/authorization" item
  tracked in `BACKLOG.md` since `004_Backend_Core`**. Multiple user
  profiles per household, each with their own login and per-profile
  settings overrides layered on top of `008_Settings`'s existing
  household-wide model.
  - **Architecture decision**: extends the session *mechanism* but keeps
    the credential *models* separate. `app/core/sessions.py`'s new
    generic `InMemorySessionStore[T]` was extracted from
    `048_Admin_Panel`'s `AdminAuthService` (verified zero behavior
    change by re-running its full 41-test suite unchanged first), then
    reused for a second, independent instance backing the new
    `UserAuthService`. `ADMIN_PASSWORD` (env-only, single shared
    operator credential, gates `/api/v1/admin/*`) stays completely
    untouched — real household accounts are a parallel, DB-backed
    concept, not a replacement for it.
  - Two new tables, `users` and `user_settings` (the eleventh/twelfth —
    see `docs/architecture/03_DATABASE_DESIGN.md`), migrations `0011`
    and `0012`. Passwords hashed with stdlib-only
    `hashlib.pbkdf2_hmac('sha256', ...)` at 600,000 iterations (OWASP
    2023 minimum), never a third-party hashing dependency.
    `InvalidUserCredentials` deliberately returns the same error for
    "unknown username" and "wrong password" — a username-enumeration
    defense mirroring `AdminAuthService`'s own principle.
  - `GET /api/v1/settings` transparently overlays the caller's
    `theme`/`tts_voice`/`default_language` overrides when a valid
    `chintu_user_session` cookie is present; unauthenticated behavior is
    byte-for-byte unchanged, and `PATCH /api/v1/settings` remains
    strictly household-wide. A new `GET /api/v1/users/me/settings`
    returns the caller's own *raw, unmerged* overrides, needed so the
    Settings UI can distinguish "no override" from "an override that
    happens to equal the household default."
  - `POST /api/v1/users` is open only while zero profiles exist
    (bootstrap); once at least one exists, creating another requires an
    authenticated session. Every write endpoint acts on `/users/me` only
    — no cross-user management, a deliberate non-goal.
  - Dashboard profile switcher (`ProfileSwitcher`/`ProfilePanel`,
    mirroring `NotificationBell`'s toggle-panel pattern) on the
    Dashboard, Settings, and Conversation pages, plus a "My profile"
    section on Settings for managing personal overrides.
    `UserAuthProvider`'s `login`/`logout`/`createUser` call
    `window.location.reload()` on success rather than updating React
    state — the simplest way to make every independent `useSettings()`
    consumer across the app (theming, i18n, voice settings) pick up the
    newly-active profile, since this app has no shared query-cache
    layer.
  - **A real gap found and fixed, not silently worked around**: adding
    `ProfileSwitcher` to three routes broke 61 pre-existing frontend
    tests (`useUserAuthContext()` throwing without a `UserAuthProvider`
    ancestor) — fixed by wrapping `UserAuthProvider` into each affected
    test file's render helper, mirroring `main.tsx`'s real provider
    nesting order.
  - Backend: 99 new tests (60 unit, 39 integration). Frontend: 19 new
    tests. See the feature doc's own "Testing" and
    `docs/architecture/06_SECURITY.md`'s new "Household user
    authentication" section for the full design, including the
    documented gap that household login has no rate limiter of its own
    yet (unlike admin login).

- Full-instance backup/restore (`036_Backup_Restore`) — **opens Phase 9
  (Operations & Release)**. `GET /api/v1/admin/backup`/
  `POST /api/v1/admin/backup/restore`, gated by the existing
  `048_Admin_Panel` auth (no separate CLI — see the feature doc's own
  "Scope decision"), plus a new "Backup & restore" section on the admin
  panel (download button, file-upload restore behind a
  `window.confirm()` — this app's one deliberate use of it).
  - A single versioned zip archive (`app/domain/backup.py`'s
    `BACKUP_FORMAT_VERSION`): a manifest (format version, app version,
    the restored database's own Alembic revision — informational only,
    never enforced — table counts, file count), a full database
    snapshot taken via SQLite's own online backup API (safe against a
    live, in-use database file, unlike a raw file copy), and every file
    under `035_File_Manager`'s sandbox when configured.
  - `restore_backup()` validates the *entire* archive — manifest, zip
    structure, database sanity, a zip-slip check on every file member
    path (mirrors `035`'s own `_safe_join`) — into a temp directory
    before touching any live state, so a corrupt or malicious upload
    fails cleanly with the live instance untouched.
  - **A critical test-isolation gap found and fixed, not worked
    around**: `BackupService` reads `DATABASE_URL` directly via raw
    `sqlite3` connections (by necessity — a restore has to touch the
    literal live file), bypassing the `get_db` override
    `tests/conftest.py`'s `make_test_client()` relies on for isolation.
    Discovered when a manual smoke test briefly touched the real
    developer database before being caught and confirmed harmless.
    Fixed centrally: `make_test_client()` now also isolates
    `app.state.backup_service` by default, restoring its own documented
    "never touch the real database" guarantee — see the feature doc's
    own "A critical test-isolation gap found and fixed" and
    `docs/architecture/03_DATABASE_DESIGN.md`'s updated "Testing"
    section.
  - Deliberately excludes `SECRET_ENCRYPTION_KEY` (env-only credential —
    bundling it with the data it decrypts would defeat the point) and
    `PHOTO_FRAME_DIRECTORY` (the operator's own existing photo library,
    not app-managed content) — see the feature doc's own "Precondition
    check".
  - Backend: 24 new tests (16 unit against `BackupService` directly, 8
    integration against the real HTTP API, every one using an isolated
    `tmp_path`-backed database/files directory). Frontend: 5 new tests.

- Device control (`042_Device_Control`) — voice and dashboard control of
  smart devices, **closing Phase 8 (Plugin Ecosystem)**. Built entirely
  on `041_Home_Assistant`'s existing plugin as the device layer — no
  second protocol/vendor integration (`010_Plugin_Framework`'s SDK has
  no plugin-to-plugin dependency mechanism, so this extends
  `plugins/home-assistant/` rather than adding a second plugin — see
  the feature doc's "Architecture decision").
  - Two new `015_Intent_Router` voice handlers
    (`plugins/home-assistant/intents.py`): "turn on/off <device>"
    (matched against configured `light`/`switch` entities by friendly
    name) and a domain-wide "turn on/off the lights" shortcut (reuses
    `041`'s existing service-call endpoint with no `entity_id` — Home
    Assistant's own REST convention for "every entity in this domain",
    no new HTTP call shape needed).
  - **A second genuine SDK gap found and fixed, not worked around**:
    `backend/app/core/plugins.py`'s `Plugin` ABC gained a new optional
    `register_intents()` method — the exact trigger `041`'s own doc had
    already flagged ("revisit only when a real, concrete plugin needs
    genuine `app.state` access"), resolved narrower than that
    prediction: a plain `register_intent` callable (not the service
    instance — `app.core` still never imports `app.services`) plus two
    generic, reusable resolvers (`make_db_session`, `get_secret_encryptor`)
    for resolving Settings/Secrets outside an HTTP request. **A real
    bug was caught and fixed before shipping**: the first draft
    captured the plugin's `HomeAssistantService` singleton by value at
    plugin-import time instead of resolving it fresh at handler-call
    time, which would have silently kept intent handlers on a stale
    instance after any later swap (e.g. in tests). Caught by a test
    that swaps the fake provider *after* the app was already built and
    watching it fail before the fix. See
    `docs/architecture/05_PLUGIN_SDK.md`'s "Learnings from
    042_Device_Control" for the full writeup.
  - A "Turn off all lights" dashboard button
    (`HomeAssistantWidget.tsx`), shown whenever at least one `light`
    entity exists — reuses the same domain-wide REST call the voice
    intent makes, via a new `turnOffAllLights` callback in
    `useHomeAssistant.ts`.
  - 25 new backend tests (3 core SDK tests via a throwaway plugin, 17
    plugin-specific unit tests, 5 plugin-specific integration tests), 4
    new frontend tests. Two pre-existing `015_Intent_Router` tests
    updated for newly-correct behavior (not silently patched around):
    one asserted an exact 5-intent list that's now genuinely 7; one
    used "turn on the lights" as its example of an *unrecognized*
    utterance, which is now genuinely recognized. **A real bug in this
    feature's own new frontend code was also caught by the full test
    suite run** (not just this feature's own new tests): a widget
    computation crashed on a malformed-shaped test double because it
    read an array field outside the same fail-soft guard the rest of
    the widget's rendering already used — fixed by defensively
    guarding the access instead of relying on evaluation order between
    two independently-resolved pieces of state.
  - Full backend suite: 1473 passed, 9 pre-existing unrelated
    voice/audio-environment failures (confirmed identical to the
    baseline before this feature). Full frontend suite: 372 passed.
    `make lint` (`ruff`/`mypy`/`import-linter` backend, `eslint`/`tsc`
    frontend) green.
  - Manual QA performed against the repo's real dev backend — confirmed
    `POST /api/v1/intent/route` correctly recognizes and fails soft for
    both new intents with nothing configured, an unrelated built-in
    intent still routes correctly, and the dashboard/widget/console/
    network are all unaffected.

- Home Assistant plugin (`041_Home_Assistant`) — the first real plugin
  built against `010_Plugin_Framework`'s extension point, first Phase 8
  (Plugin Ecosystem) feature. Integrates a self-hosted Home Assistant
  instance's REST API: list entities/states, call a service (e.g. turn a
  light on/off). Packaged entirely under `plugins/home-assistant/`
  (`domain.py`/`provider.py`/`service.py`/`router.py`/`plugin.py`),
  mounted at `/api/v1/plugins/home-assistant` via the plugin framework's
  own registration mechanism — no ad hoc router edits. Optional/
  disableable — the app works fully with no Home Assistant instance
  configured, matching every other integration's fail-soft posture.
  - **A genuine SDK fix, not a workaround**: `backend/app/core/plugins.py`'s
    plugin loader originally loaded `plugin.py` as a bare top-level
    module, so a multi-file plugin's relative imports between its own
    sibling modules (`from .domain import X`) failed — the trivial
    single-file `hello-plugin` reference never exercised this. Fixed via
    a per-plugin namespace package (`_ensure_plugin_namespace_package`),
    collision-safe across plugins with same-named sibling modules — a
    naive `sys.path`-based fix was considered and rejected for exactly
    that collision risk. A new public `import_plugin_submodule()` helper
    lets a plugin's own tests import its internals directly. See
    `docs/architecture/05_PLUGIN_SDK.md`'s "Learnings from
    041_Home_Assistant" for the full writeup, including two other points
    of friction correctly left as-is (Settings/Secrets requiring core
    touches; `on_startup()`/`on_shutdown()` having no `app.state` access)
    and a real `mypy` scope gap in `make lint` itself (`plugins/` isn't
    covered) that was found and worked around in this feature's own
    tests, not silently ignored.
  - `homeassistant_base_url` — a new DB-overridable Setting
    (`GET`/`PATCH /api/v1/settings`), mirroring `weather_location`'s own
    shape exactly. The long-lived access token is a Secret
    (`PUT`/`DELETE /api/v1/plugins/home-assistant/token`), never a plain
    Setting — mirrors `weather_api_key`'s own write-only shape.
  - A dashboard widget (`HomeAssistantWidget.tsx`) listing entities with
    a toggle for light/switch domains, the first widget contributed by a
    plugin rather than a core feature (`"home_assistant"` appended to
    `DASHBOARD_WIDGET_IDS`) — a hand-written component calling the
    plugin's REST API directly, not a dynamic plugin-UI-registration
    system (out of `010`'s scope, confirmed unnecessary in practice).
  - Deliberately REST-only, not WebSocket, despite the brief mentioning
    both — see the feature doc's "API surface decision" for the full
    reasoning (every existing integration in this app is already
    request/response REST-poll-based; live push via Home Assistant's own
    WebSocket API is documented, undone future scope).
  - 51 new backend tests (core plugin-framework coverage for the SDK fix,
    plus provider/service/router-integration/settings-extension tests
    for the plugin itself), 15 new frontend tests. Full backend suite:
    1448 passed, 9 pre-existing unrelated voice/audio-environment
    failures (confirmed identical to the baseline before this feature).
    Full frontend suite: 368 passed. `make lint` (`ruff`/`mypy`/
    `import-linter` backend, `eslint`/`tsc` frontend) green.
  - Manual QA performed against the repo's real dev backend and
    dashboard — confirmed both plugins list correctly, the widget/
    Settings fields render and fail soft correctly with nothing
    configured, and every other dashboard/settings feature remains
    unaffected.
  - **Phase 8 does not close** — `042_Device_Control` has not started.

- Public/remote-access hardening for the web dashboard (`040_Web_App`)
  — **closes Phase 7 (Clients)**. Resolved its own precondition first:
  not a second web client — `frontend-dashboard/` already is Digital
  Chintu's one web client (`005_Frontend_Framework`/`007_Dashboard`);
  reframed as hardening it for reachability beyond a trusted LAN.
  - Admin login rate limiting (`backend/app/core/rate_limit.py`'s
    `RateLimiter`, wired into `POST /admin/auth/login` only) — closes
    `048_Admin_Panel`'s own "no rate limiting on login attempts" gap.
    `10` attempts per `60`s by default
    (`ADMIN_LOGIN_RATE_LIMIT_MAX_ATTEMPTS`/
    `ADMIN_LOGIN_RATE_LIMIT_WINDOW_SECONDS`), a successful login resets
    the window.
  - Baseline security response headers
    (`backend/app/core/security_headers.py`'s
    `SecurityHeadersMiddleware`, and the same headers added to
    `frontend-dashboard/nginx.conf`): `X-Content-Type-Options`,
    `X-Frame-Options`, `Referrer-Policy`, `Permissions-Policy`.
    Deliberately no `Strict-Transport-Security` or
    `Content-Security-Policy` — see the feature doc's "Non-goals".
  - WebSocket handshake origin check
    (`backend/app/core/ws_origin.py`) for `/ws/conversation` and
    `/ws/notifications` — `CORSMiddleware` never covered the WebSocket
    upgrade at all, so both sockets were previously reachable from any
    origin regardless of `CORS_ORIGINS`; now reuses the same allow-list
    REST already enforces.
  - `nginx.conf` also gained gzip for text assets and split
    cache-control (`no-cache` on `index.html`, a 1-year immutable
    cache on Vite's content-hashed assets). **Manual QA against a real
    Docker build caught and fixed a genuine bug**: nginx's `add_header`
    doesn't merge with a parent block's `add_header` set once a child
    `location` declares its own, so the first draft silently served
    zero security headers on `index.html` and every hashed asset.
  - 24 new backend tests (unit + integration); full existing backend
    suite re-run and confirmed still green. No backend/frontend
    application code changed beyond the new middleware/config — every
    existing dashboard feature verified unaffected.

- Android client (`039_Android_App`) — the first mobile client, React
  Native (TypeScript, bare `@react-native-community/cli`), consuming
  `038_Mobile_API`'s contract. Resolves `frontend-mobile/`'s long-open
  native-vs-React-Native framework decision, deliberately deferred by
  `038` to this feature — see `frontend-mobile/README.md`'s "Framework
  decision" for the full evaluation against cross-platform/no-paid-
  services/offline-first.
  - Covers the Dashboard (007) and the full Phase 4 productivity set:
    Home screen (live assistant name + server reachability + nav grid),
    Reminders, Alarms, Todos, Shopping List, Notes (with search), and a
    read-only Calendar (with a "Remind me" shortcut reusing
    `POST /api/v1/reminders` directly).
  - `frontend-mobile/src/api/`: a shared typed fetch client
    distinguishing "server unreachable" from a real HTTP error, plus one
    hand-copied `snake_case` module per resource — matches
    `frontend-dashboard`'s own convention; see "Casing/client-generation
    decision, revisited" below.
  - `frontend-mobile/src/hooks/`: a shared `useApiResource` loading/
    ready/error/unreachable state machine, layered by one `use*` hook
    per resource.
  - **Confirms the trigger `038_Mobile_API` wrote down for the
    `snake_case`-vs-generated-TypeScript-client question**
    (`DEPENDENCY_GRAPH.md`): a TypeScript-capable framework (React
    Native) is now real, but this feature deliberately still keeps
    hand-copied interfaces rather than bundling a new codegen pipeline
    into the same change that first proves the native Android build
    toolchain works — generating a client into the still-empty
    `shared/` is real, now-unblocked follow-up work.
  - Native Android build verified for real: React Native 0.86's Android
    Gradle Plugin requires JDK 17 (up from 11) — installed portably
    (user-directory, no admin rights) specifically to run a genuine
    `./gradlew assembleDebug`, not just trust the JS-layer tests.
  - 51 new tests (Jest + React Native Testing Library): API client,
    resource modules, the shared resource hook, and every screen.
  - `Makefile`'s `lint`/`format`/`test` targets extended to include
    `frontend-mobile` alongside `backend`/`frontend-dashboard`.
  - No backend or `frontend-dashboard` files touched — verified both
    remain fully functional.

- Mobile API review and extensions (`038_Mobile_API`) — the entire
  existing REST/WebSocket surface reviewed specifically for a mobile
  client's needs (auth/session model, push-notification hook point,
  payload size for constrained connections) and extended, not forked.
  Defines the contract `039_Android_App`/`040_Web_App` will consume;
  deliberately does not resolve `039`'s own still-open native-vs-
  React-Native framework decision.
  - `048_Admin_Panel`'s cookie-based session auth
    (`app/api/v1/deps.py`'s `require_admin_session`) now also accepts
    an `Authorization: Bearer <token>` header — a native client can't
    rely on `HttpOnly` cookie-jar persistence the way a browser does.
    `POST /admin/auth/login`'s response body now also returns the raw
    session id (`session_token`); the existing cookie flow is
    unchanged.
  - New push-notification device registry:
    `POST`/`DELETE /api/v1/notifications/devices`
    (`backend/app/domain/push_devices.py`, tenth DB table,
    `push_devices`, migration `0010`). Registry only — no actual push
    delivery exists yet (no FCM/APNs integration); a future
    push-delivery feature would implement `NotificationSink` and read
    from this table, the same "honest stub" discipline
    `017_Reminders`'s `LoggingNotificationSink` established.
  - `GZipMiddleware` (`backend/app/main.py`) transparently compresses
    every response over 500 bytes — a real payload-size win for
    constrained mobile connections, with zero client-side changes
    needed anywhere (every client already sends
    `Accept-Encoding: gzip`).
  - **Resolved the long-standing `snake_case`-vs-generated-TypeScript-
    client question** (`DEPENDENCY_GRAPH.md`,
    `docs/architecture/02_REPOSITORY_STRUCTURE.md`, `BACKLOG.md`):
    keep `snake_case`, no generated client yet — the real trigger is
    `039`'s own framework choice (only pays off if React Native), and
    every endpoint already has a real `response_model` so
    `/openapi.json` is ready as a codegen source whenever that's
    actually needed, with zero backend prep required.
  - A real, unrelated bug caught and fixed during this pass: three
    `048_Admin_Panel` integration tests silently assumed no
    `ADMIN_PASSWORD` was configured in the ambient environment — made
    hermetic, the same fix `035_File_Manager` needed for its own
    "unconfigured by default" assumption.
  - Backend tests: `test_deps.py`, `test_push_device_repository.py`,
    `test_push_device_service.py` (unit), `test_push_devices_api.py`,
    `test_gzip_compression.py`, extended `test_admin_api.py`
    (integration, bearer-token auth including the same auth-bypass
    rigor `048`'s own suite established) — 42 new tests. No frontend
    changes — the dashboard client needed none and was verified still
    fully functional.
- Admin panel (`backend/app/domain/admin_auth.py`,
  `app/services/admin_auth_service.py`,
  `app/api/v1/endpoints/admin.py`, `048_Admin_Panel`) — a system
  overview (app identity, configured-feature status) and plugin
  listing behind a minimal, single-shared-credential auth gate
  (`ADMIN_PASSWORD`, env-only, unset/disabled by default). **The first
  feature in this app requiring any authentication at all** —
  explicitly scoped to just the new `/api/v1/admin/*` surface after
  confirming with the user that repo-wide, multi-user authentication
  should stay deferred to `037_User_Profiles`; every other endpoint
  remains unauthenticated. Sessions are in-memory and single-process
  (mirroring `016_Session_Memory`'s own design), carried in an
  `HttpOnly`/`SameSite=Lax` cookie scoped to `/api/v1/admin`;
  passwords are compared in constant time (`hmac.compare_digest`);
  every auth failure (missing/forged/expired/unconfigured) returns an
  identical `401`. **This closes Phase 6 (UI Depth).**
- `GET /api/v1/admin/auth/status`, `POST /api/v1/admin/auth/login`,
  `POST /api/v1/admin/auth/logout`, `GET /api/v1/admin/overview`
  (protected) — new REST surface.
- Frontend: `frontend-dashboard/src/api/admin.ts`/`api/plugins.ts`,
  `admin/AdminAuthProvider.tsx` (scoped to the new `/admin` route
  only), `routes/AdminPage.tsx` (login form, system overview, plugins
  list, and two clearly-labeled extension-point placeholders for
  user/profile management and logs, pending `037_User_Profiles`/
  `043_Logging`). Reachable only via `components/voice/FallbackNav.tsx`'s
  already-collapsed manual navigation menu — no Dashboard tile, since
  this is an operator surface, not a household-facing one.
- Backend tests: `test_admin_auth_service.py` (unit — full sliding-
  expiry matrix via an injectable fake clock), `test_admin_api.py`
  (integration — including a dedicated auth-bypass suite: no cookie, a
  forged cookie, a session from a different service instance, and an
  unconfigured panel, all rejected with `401`) — 31 new tests.
  Frontend: `AdminAuthProvider.test.tsx`, `AdminPage.test.tsx` — 13 new
  tests. No E2E — an opt-in, env-only-configured feature, same
  convention as `027_Photo_Frame`/`034_Search`/`035_File_Manager`.
- Sandboxed file manager (`backend/app/domain/files.py`,
  `app/core/files/local_directory_provider.py`,
  `app/services/file_manager_service.py`, `035_File_Manager`) — browse,
  upload, download, and delete files under a single operator-configured
  directory (`FILE_MANAGER_ROOT`, env-only, unset/disabled by default).
  **Flagged security-sensitive**: every filesystem-touching operation
  funnels through one path-traversal-safe containment check
  (`_safe_join`), extending `027_Photo_Frame`'s own `resolve_path()`
  pattern with null-byte rejection, cross-OS absolute-path pre-checks
  (both POSIX and Windows conventions, regardless of host OS), and
  backslash normalization — documented in depth in
  `docs/architecture/06_SECURITY.md`'s new "Sandboxed file access"
  section. Uploads are exclusive-create only (never silently overwrite)
  and capped by actually counting bytes read, not by trusting
  `Content-Length`.
- `GET /api/v1/files/status`, `GET /api/v1/files`,
  `POST /api/v1/files/upload` (multipart), `DELETE /api/v1/files`,
  `GET /api/v1/files/content` — new REST surface. `python-multipart`
  added as a base dependency (this app's first multipart/form-data
  endpoint).
- `backend/app/domain/dashboard_layout.py`'s `DASHBOARD_WIDGET_IDS`
  gained a `"files"` entry, picked up automatically (visible by
  default) by any existing user's saved dashboard layout via
  `030_Dynamic_UI`'s own forward-compatible reconciliation — no
  migration needed.
- Frontend: `frontend-dashboard/src/api/files.ts`/`useFileManager.ts`,
  a new `apiPostFormData` helper in `api/client.ts`,
  `components/dashboard/FilesWidget.tsx` (compact dashboard tile) and
  `routes/FileManagerPage.tsx` (full browser at `/files` — breadcrumb
  navigation, upload, download, delete), i18n keys added (English +
  Spanish).
- Backend tests: `test_local_directory_file_provider.py`,
  `test_file_manager_service.py` (unit — including a dedicated
  parametrized path-traversal/absolute-path/null-byte/symlink attack-case
  matrix), `test_files_api.py` (integration — the same attack cases
  exercised through the real HTTP layer) — 151 new tests. Frontend:
  `useFileManager.test.tsx`, `FilesWidget.test.tsx`,
  `FileManagerPage.test.tsx` — 15 new tests. No E2E — an opt-in,
  env-only-configured feature, same convention as `027_Photo_Frame`/
  `034_Search`.

- User-configurable dashboard layout (`backend/app/domain/dashboard_layout.py`,
  extended `backend/app/domain/settings.py`/`services/settings_service.py`/
  `api/v1/endpoints/settings.py`, `030_Dynamic_UI`) — reorder, show, or
  hide any of the Dashboard's 14 grid widgets, persisted via a new
  `dashboard_layout` Setting on `008_Settings`' existing generic
  key/value `settings` table (no new table, no migration). The stored
  value is fail-soft (a corrupt/malformed row falls back to "every
  widget, original order, all visible" rather than breaking
  `GET /api/v1/settings`) and forward-compatible (a widget a future
  feature adds is appended, visible by default, to a layout saved before
  that widget existed). Second Phase 6 (UI Depth) feature.
- `GET`/`PATCH /api/v1/settings` gained a `dashboard_layout` field
  (`[{"id": str, "visible": bool}, ...]`) — no new endpoint.
- Frontend: `frontend-dashboard/src/dashboard/widgetLayout.ts`,
  `components/dashboard/DashboardLayoutSection.tsx` (a drag-to-reorder +
  show/hide editor on the Settings page, using framer-motion's own
  `Reorder.Group`/`Reorder.Item` — already a dependency, no new one
  added). `DashboardPage.tsx` now renders its widget grid from the
  fetched layout instead of a hardcoded sequence, falling back to the
  original full/default order while settings are loading.
- Backend tests: `test_dashboard_layout.py` (unit), extended
  `test_settings_service.py`/`test_settings_api.py` — 100% coverage on
  every new/modified module. Frontend: `DashboardLayoutSection.test.tsx`,
  extended `DashboardPage.test.tsx`/`SettingsPage.test.tsx`/
  `App.test.tsx`/`ConversationPage.test.tsx`. E2E:
  `tests/e2e/dynamic-ui.spec.ts` (hide a widget through the real Settings
  UI, confirm it's gone from the real dashboard, confirm it survives a
  reload).
- In-app notification center (`backend/app/domain/notifications.py`
  (extended), `backend/app/repositories/notification_repository.py`,
  `backend/app/services/notification_service.py`,
  `backend/app/core/notifications/{broadcaster,notification_center_sink}.py`,
  `029_Notifications`) — the real notification delivery mechanism
  `017_Reminders`/`018_Alarms` originally stubbed an interface for
  (`NotificationSink`, shipped with a `LoggingNotificationSink` stand-in),
  now implemented for real: every notification is persisted to a bounded
  history (`notifications` table, the ninth, pruned to the most recent
  `NOTIFICATION_HISTORY_LIMIT` on every write) and pushed live to every
  connected client over a new `GET /api/v1/ws/notifications` WebSocket.
  `ReminderRuntime`/`AlarmRuntime` (in `app/main.py`) now use the real
  `NotificationCenterSink` instead of `LoggingNotificationSink` —
  `AlarmNotificationSink` was refactored to delegate to an injected
  `NotificationSink` (so an alarm still appears in the in-app center)
  before adding its own louder TTS announcement on top, rather than
  logging directly. First Phase 6 (UI Depth) feature.
- New endpoints: `GET /api/v1/notifications`,
  `PATCH /api/v1/notifications/{id}` (`{"read": true|false}`),
  `POST /api/v1/notifications/read-all`,
  `DELETE /api/v1/notifications/{id}`, `DELETE /api/v1/notifications`
  (clear all), `GET /api/v1/ws/notifications`.
- Frontend: `frontend-dashboard/src/notifications/` (`NotificationCenterContext`/
  `NotificationCenterProvider`/`useNotificationCenterContext`, mounted once
  at the app root alongside `MediaControllerProvider`), `src/api/notifications.ts`,
  and `components/notifications/{Toast,ToastStack,NotificationBell,NotificationPanel}.tsx`
  — a bell icon (with an unread badge) placed on every AppShell-child page
  alongside the existing manual-navigation fallback, and an app-wide toast
  stack mounted once in `AppShell.tsx`.
- First extracted shared design tokens beyond `glass`
  (`docs/architecture/09_UI_DESIGN_SYSTEM.md`): a `--shadow-elevated` token
  and a `floating-surface` Tailwind utility (`glass` + real elevation),
  used by both the toast stack and the notification bell's dropdown
  history panel — the first UI feature needing the same "floats above the
  page" surface in more than one place.
- Backend tests: `test_notification_repository.py`,
  `test_notification_service.py`, `test_notification_broadcaster.py`,
  `test_notification_center_sink.py` (unit — 100% coverage on every new/
  modified notification module, including the refactored
  `AlarmNotificationSink`), `test_notifications_api.py` (integration,
  including a real WebSocket push test) — 49 new tests, plus
  `test_migrations.py` extended for revision `0009`. Frontend:
  `NotificationCenterProvider.test.tsx`, `NotificationBell.test.tsx`,
  `Toast.test.tsx`, `ToastStack.test.tsx` — 29 new tests, plus
  `DashboardPage.test.tsx`/`ConversationPage.test.tsx`/
  `SettingsPage.test.tsx`/`App.test.tsx` extended for the new bell/toast
  wiring. E2E: `tests/e2e/notifications.spec.ts` (a fired reminder pushed
  live to the bell/toast/history, through the real backend and a real
  browser WebSocket connection).
- Media Controller (`backend/app/domain/media.py`,
  `backend/app/services/media_controller_service.py`,
  `backend/app/core/media/spotify_media_source.py`,
  `028_Media_Controller`) — a single now-playing widget/control surface
  that adapts to whichever media source is active (Spotify or YouTube),
  the sixth and final Phase 5 (Media & Info) feature. **This closes
  Phase 5.** Composes entirely over `025_Spotify`'s and `026_YouTube`'s
  own already-existing capabilities, adding no new playback capability
  of its own. The abstraction genuinely splits across two layers rather
  than one shared interface: a real backend `MediaSource` Protocol for
  backend-authoritative sources (today: just Spotify, via a thin
  `SpotifyMediaSource` adapter, not a second Spotify integration), and a
  frontend-only `NowPlayingInfo` shape
  (`frontend-dashboard/src/media/MediaControllerContext.ts`) that both
  Spotify's backend response and YouTube's entirely client-side state
  (verified to have no backend truth at all) normalize into. Whichever
  source was most recently activated wins when both are active — tracked
  via a React ref pattern so a just-started source takes over
  immediately, not one render cycle later. No new Setting, Secret,
  database table, or WebSocket event.
- New endpoints: `GET /api/v1/media/now-playing`,
  `POST /api/v1/media/{play,pause,next,previous}`.
- `NowPlayingTile.tsx` (dashboard tile) and `MediaPage.tsx` (fullscreen
  `/media` route) both become real, replacing their long-standing
  placeholder content. `YouTubeWidget.tsx`'s "selected video" state
  moved from local component state into the new shared
  `MediaControllerContext`, since it's the only place that state can
  live (no backend counterpart exists for it).
- Backend tests: `test_spotify_media_source.py`,
  `test_media_controller_service.py` (unit — 100% coverage on every new
  module), `test_media_api.py` (integration) — 40 new tests. Frontend:
  `useNowPlaying.test.tsx` (via `renderHook`), `NowPlayingTile.test.tsx`,
  `MediaPage.test.tsx`, extended
  `YouTubeWidget.test.tsx`/`DashboardPage.test.tsx`/`App.test.tsx`.
- Photo Frame slideshow (`backend/app/services/photo_service.py`,
  `backend/app/core/photos/local_directory_provider.py`,
  `027_Photo_Frame`) — a slideshow/ambient display mode on the
  Dashboard, the fifth Phase 5 (Media & Info) feature (`028_Media_
  Controller` remains open, so Phase 5 isn't fully closed yet), sourced
  from a local directory of image files — no account, no OAuth, no
  external API required at all for the core feature, the strongest "no
  paid services" posture of any Phase 5 feature since nothing external
  is involved in the happy path whatsoever. A remote source (Google
  Photos) was considered and explicitly deferred after verification,
  not just left out of scope: Google's own March 2025 Library API
  restriction now limits third-party apps to only media items the app
  itself created, making it functionally unable to read a user's actual
  photo library — a hard dead end for this feature's obvious use case,
  not a licensing/quota trade-off like `023`/`025`/`026`'s own provider
  decisions. `app/domain/photos.py`'s `PhotoProvider` Protocol stays
  generic enough for a real future remote source without a redesign.
  `resolve_path()`'s path-traversal defense (handling both `../`
  sequences and the classic `Path.__truediv__` absolute-path-join
  gotcha) is verified by a dedicated test. Reuses the already-existing
  `photo_frame_enabled` Setting for the on/off toggle — no new Setting
  or Secret introduced.
- New endpoints: `GET /api/v1/photos/status`, `GET /api/v1/photos`,
  `GET /api/v1/photos/{photo_id}/image`.
- `PhotoFrameSlideshow.tsx` is a new shared component (auto-advancing
  rotation with a crossfade) used by both the dashboard's on-page
  `PhotoFramePanel` and the fullscreen `PhotoFramePage`, replacing both
  placeholders' decorative content with a real, working slideshow.
- Backend tests: `test_local_directory_photo_provider.py`,
  `test_photo_service.py` (unit — 100% coverage on every new module),
  `test_photos_api.py` (integration, against real temp directories —
  including a path-traversal-rejection test) — 33 new tests. Frontend:
  `PhotoFrameSlideshow.test.tsx`, `PhotoFramePanel.test.tsx`, rewritten
  `PhotoFramePage.test.tsx`, extended
  `DashboardPage.test.tsx`/`App.test.tsx`.
- YouTube search/playback (`backend/app/services/youtube_service.py`,
  `backend/app/core/youtube/youtube_data_api_provider.py`,
  `026_YouTube`) — a search/playback surface for YouTube content, the
  fourth Phase 5 (Media & Info) feature, using the official YouTube
  Data API v3 (search, a genuinely free/documented 10,000-unit/day
  quota) plus the official YouTube IFrame Player API (playback,
  entirely client-side, no credential needed at all). `youtube_api_key`
  reuses `023_Weather`'s secrets storage exactly as its own precondition
  asked — the simplest credential shape in this app, no OAuth needed. No
  paired Setting at all, unlike `023`/`024` — a search query is
  per-request input, not stored configuration. `yt-dlp` (stream
  extraction) was considered and explicitly rejected after verifying
  current terms: a 2026 federal lawsuit invokes the DMCA's
  anti-circumvention provision specifically over `yt-dlp` usage, and
  YouTube is actively countering extraction tools technically ("SABR"
  blocking) — a materially worse legal/maintenance posture than the
  official, stable Data API (see `026`'s own "Provider decision" for
  the sourced writeup).
- New endpoints: `GET /api/v1/youtube/status`,
  `POST /api/v1/youtube/search`, `PUT`/`DELETE /api/v1/youtube/api-key`.
- A real Dashboard `YouTubeWidget` (search box, results list, inline
  embedded playback via the IFrame Player API) is a brand-new grid
  tile, deliberately separate from the pre-existing `NowPlayingTile`
  placeholder (reserved for `028_Media_Controller`). New Settings-page
  YouTube Data API key field.
- Backend tests: `test_youtube_data_api_provider.py`,
  `test_youtube_service.py` (unit — 100% coverage on every new module),
  `test_youtube_api.py` (integration) — 29 new tests. Frontend:
  `YouTubeWidget.test.tsx`, extended
  `DashboardPage.test.tsx`/`App.test.tsx`/`SettingsPage.test.tsx`.
- Spotify playback control (`backend/app/services/spotify_service.py`,
  `backend/app/core/spotify/spotify_provider.py`, `025_Spotify`) —
  playback control/status via a user's own Spotify account (OAuth
  Authorization Code flow), the third Phase 5 (Media & Info) feature,
  and the first to actually need `023_Weather`'s secrets storage for
  what it was designed for: OAuth tokens. Three real Secrets
  (`spotify_client_id`, `spotify_client_secret`, `spotify_refresh_token`)
  — no new Setting at all, unlike `023`/`024`. `SpotifyService` is the
  one stateful singleton among this phase's services, holding a single
  short-lived, in-memory OAuth state nonce between the authorize and
  callback endpoints. Optional and fully disableable — Digital Chintu
  itself charges nothing and works fully with this feature unconfigured;
  Spotify's own platform separately requires Premium both for playback
  control and (as of a verified February 2026 policy change) for the
  Developer Dashboard app's owner, capped at 5 allow-listed accounts in
  Development Mode — a real, verified external constraint, not a Digital
  Chintu charge (see `025`'s own "Provider decision" for the sourced
  writeup).
- New endpoints: `GET /api/v1/spotify/status`,
  `PUT`/`DELETE /api/v1/spotify/credentials`,
  `GET /api/v1/spotify/authorize`, `GET /api/v1/spotify/callback`
  (redirect, not JSON), `DELETE /api/v1/spotify/disconnect`,
  `GET /api/v1/spotify/playback`,
  `POST /api/v1/spotify/playback/{play,pause,next,previous}`.
- A real Dashboard `SpotifyWidget` (current track/artist/album art,
  play/pause/skip controls) is a brand-new grid tile, deliberately
  separate from the pre-existing `NowPlayingTile` placeholder (reserved
  for `028_Media_Controller`). New Settings-page Spotify section
  (client ID/secret fields, Connect/Disconnect).
- Backend tests: `test_spotify_provider.py`, `test_spotify_service.py`
  (unit — 100% coverage on every new module), `test_spotify_api.py`
  (integration) — 63 new tests. Frontend: `SpotifyWidget.test.tsx`,
  extended `DashboardPage.test.tsx`/`App.test.tsx`/`SettingsPage.test.tsx`.
- News (`backend/app/services/news_service.py`,
  `backend/app/core/news/rss_provider.py`, `024_News`) — a headline feed
  on the Dashboard from a user-supplied RSS/Atom feed URL, the second
  Phase 5 (Media & Info) feature. Deliberately reintroduces **no** new
  secrets-management surface — an RSS/Atom feed URL carries no
  credential, so `023_Weather`'s `SecretsService` is not reused here (a
  finding stated explicitly, not just assumed — see `024`'s own
  "Precondition check"). RSS was chosen over a paid/keyed news API
  (NewsAPI.org and similar) specifically to avoid reintroducing the
  secrets-management need `023` had just resolved, for no functional
  benefit over RSS on this feature's "headline feed" scope.
  `app/core/news/rss_provider.py`'s `RssNewsProvider` fetches the
  configured feed (`httpx`) and parses it with `feedparser`
  (BSD-2-Clause, verified license/maintenance status before committing).
  `news_feed_url` is a new, clearable DB-overridable Setting (reusing
  `022_Google_Calendar`'s/`023_Weather`'s exact pattern) — no paired
  Secret. No new database table or migration — headlines have no
  persistence.
- A real Dashboard `NewsWidget` (headline list, each linking out to its
  source article in a new tab with `rel="noopener noreferrer"`, an
  unconfigured/failed hint, an empty state) is a brand-new grid tile.
  New Settings-page "News feed URL" field, clearable back to unset.
- Backend tests: `test_rss_provider.py`, `test_news_service.py` (unit —
  100% coverage on every new module), `test_news_api.py` (integration),
  extended `test_settings_service.py`/`test_settings_api.py`. Frontend:
  `NewsWidget.test.tsx`, extended `DashboardPage.test.tsx`/
  `App.test.tsx`/`SettingsPage.test.tsx`.
- Secrets management (`backend/app/services/secrets_service.py`,
  `backend/app/core/secrets/fernet_encryptor.py`, groundwork for Phase 5)
  — resolves `BACKLOG.md`'s "decide a secrets-management story before
  Phase 5" item, designed once as shared infrastructure rather than
  solved ad hoc for `023_Weather` alone. An encrypted `secrets` table
  (the **eighth** real database table, migration
  `0008_create_secrets_table.py`) holds Fernet-encrypted ciphertext only,
  decryptable only with a single env-only master key
  (`SECRET_ENCRYPTION_KEY`, never DB-overridable — the database is
  exactly what it protects). `SecretsService.set_secret`/`get_secret`/
  `delete_secret`/`list_secret_names` is the contract every later Phase 5
  integration (`024_News`, `025_Spotify`, `026_YouTube`,
  `027_Photo_Frame`, `028_Media_Controller`) should call directly. **No
  REST endpoint ever returns a decrypted value** — a generic
  introspection router (`GET /api/v1/secrets`, names only;
  `DELETE /api/v1/secrets/{name}`, idempotent) covers admin/debugging
  visibility, while each feature exposes its own friendly, validated
  write endpoint. An OS keyring (unreliable on headless Linux/Docker,
  this app's primary deployment targets) and a full external vault
  (disproportionate operational overhead for a single-tenant, self-hosted
  app) were both considered and explicitly rejected — see
  `docs/architecture/06_SECURITY.md`'s new "Secrets management" section
  for the full design rationale.
- Weather (`backend/app/services/weather_service.py`,
  `backend/app/core/weather/openweathermap_provider.py`, `023_Weather`)
  — current conditions plus a short forecast for a configured location,
  surfaced on the Dashboard, opening Phase 5 (Media & Info). Uses
  OpenWeatherMap's free tier (1,000,000 calls/month, no credit card —
  verified against its current pricing page before committing), chosen
  over the keyless Open-Meteo specifically because this feature needed a
  real API key to exercise the secrets-management mechanism above, and
  over WeatherAPI.com's smaller, less battle-tested free tier — see
  `023`'s own "Provider decision" for the full comparison.
  `weather_location` is a new, clearable DB-overridable Setting (reusing
  `022_Google_Calendar`'s exact pattern); the OpenWeatherMap API key is
  deliberately **not** a Setting — it's a Secret, set via
  `PUT`/`DELETE /api/v1/weather/api-key` and never echoed back by any
  endpoint. A real Dashboard `WeatherWidget` (current temperature/
  condition, a feels-like/humidity/wind detail line, a short forecast
  strip) replaces the dashboard's last remaining `PlaceholderWidget` tile
  — with no callers left, `PlaceholderWidget.tsx` and its test were
  deleted as dead code.
- Backend tests: `test_fernet_encryptor.py`, `test_secrets_service.py`,
  `test_openweathermap_provider.py`, `test_weather_service.py` (unit —
  100% coverage on every new module), `test_secrets_api.py`,
  `test_weather_api.py` (integration), extended `test_settings_service.py`/
  `test_settings_api.py`/`test_migrations.py`. Frontend:
  `WeatherWidget.test.tsx`, extended `DashboardPage.test.tsx`/
  `App.test.tsx`/`SettingsPage.test.tsx`.
- Google Calendar integration (`backend/app/services/calendar_service.py`,
  `backend/app/core/calendar/ics_provider.py`, `022_Google_Calendar`) —
  read-only upcoming events from a user's Google Calendar, surfaced on
  the Dashboard, closing Phase 4 (Productivity). **The first feature
  needing OAuth against a third-party provider** — rather than solving
  secrets management ad hoc or pulling that decision forward a phase
  early, this feature scoped itself to Google Calendar's own read-only
  "secret address in iCal format" feed: no OAuth client, no access/
  refresh token, no sign-in flow inside this app at all. See the feature
  doc's "Precondition check" and `BACKLOG.md`'s updated secrets-management
  item for the full reasoning.
- `google_calendar_ics_url` is a new DB-overridable Setting (reusing
  `008_Settings`'s mechanism exactly like `031_Voice_Settings` did) —
  **the first Setting genuinely needing "clear it back to unset"**
  semantics, extending the `X_provided` clearable-optional-field pattern
  `019_Todo`/`020_Shopping_List`/`021_Notes` established for table
  columns to `SettingsUpdate` itself for the first time, plus a new
  `SettingsRepository.delete()` method.
- `app/core/calendar/ics_provider.py`'s `IcsCalendarProvider` fetches and
  parses the feed (`icalendar`, BSD-licensed) and expands `RRULE`
  recurrence into concrete upcoming occurrences (`python-dateutil`,
  Apache-2.0/BSD-3-Clause — deliberately not the more turnkey but
  LGPL-3.0 `recurring-ical-events`), honoring `EXDATE` exclusions and
  preserving each occurrence's original duration.
- `GET /api/v1/calendar/status`, `GET /api/v1/calendar/events` —
  `CalendarService` raises a single `CalendarUnavailable` for every
  failure mode (not configured, or the feed fetch/parse failed),
  mirroring `034_Search`'s `SearchUnavailable` fail-soft shape.
- A real Dashboard `CalendarWidget` (upcoming events list, an
  unconfigured/failed hint, a per-event "Remind me" button) is a
  brand-new grid tile. "Remind me" reuses `017_Reminders`'s existing
  `POST /api/v1/reminders` directly — zero backend changes needed for
  that integration. A new Settings-page "Calendar" section holds the ICS
  URL field.
- Backend tests: `test_ics_provider.py`, `test_calendar_service.py`
  (unit — 100% coverage on every new module), extended
  `test_settings_service.py`, `test_calendar_api.py` (integration),
  extended `test_settings_api.py`. Frontend: `CalendarWidget.test.tsx`,
  extended `DashboardPage.test.tsx`/`App.test.tsx`/`SettingsPage.test.tsx`.
- Notes (`backend/app/services/note_service.py`,
  `backend/app/repositories/note_repository.py`, `021_Notes`) —
  create/edit/delete free-text notes with an optional, clearable title
  and a required body, searchable in-app. Reuses `019_Todo`'s/
  `020_Shopping_List`'s repository/service/API pattern exactly, with the
  simplest backend footprint of any Phase 4 feature so far: no
  scheduler, no notification sink, no settings, no `app/main.py`
  changes.
- `notes` is the **seventh** real database table (migration
  `0007_create_notes_table.py`, straight-line continuation of `020`'s
  `0006`), reusing `reminders`'/`alarms`'/`todos`'/`shopping_items`'
  surrogate integer primary key convention. `get_all()` orders by
  `updated_at` descending (most-recently-edited first) — a
  notes-specific ordering, distinct from every other table so far.
- In-app note search (`GET /api/v1/notes?q=...`) is a real, working
  capability now that `034_Search` exists — but deliberately its **own**
  mechanism, not a merge into `034`'s already-shipped, web-only
  `SearchService`/`SearchWidget`. `034`'s own Non-goals had explicitly
  anticipated this exact moment, framing in-app search as "a separate
  `SearchProvider` implementation or a second, differently-shaped
  intent" once Phase 4 content existed; this feature chose the fully
  separate path rather than touching a previously-shipped feature's
  behavior beyond what was asked — the same discipline
  `015_Intent_Router`'s own Non-goals already established for
  `014_Conversation_UI`. Search needed no dedicated index or schema
  change: `note_repository.py`'s `get_all(query=...)` filters directly
  against the existing `title`/`body` columns via a case-insensitive SQL
  `LIKE`.
- `GET`/`POST`/`GET/{id}`/`PATCH`/`DELETE /api/v1/notes[/{id}]` — same
  partial-update shape every prior feature here established; `title` is
  clearable the same way `019`'s `due_at`/`020`'s `quantity` are.
- A real Dashboard `NotesWidget` (add form, live search-as-you-type with
  no debounce — a local `LIKE` query is cheap enough to re-run on every
  keystroke, unlike `034_Search`'s real network round-trip — inline
  edit, delete) is a brand-new grid tile — no prior placeholder existed
  for notes.
- Backend tests: `test_note_repository.py`, `test_note_service.py` (unit
  — 100% coverage on every new module, including a dedicated
  search-filter test class), extended `test_migrations.py`,
  `test_notes_api.py` (integration, including its own search-filter test
  class). Frontend: `NotesWidget.test.tsx`, extended
  `DashboardPage.test.tsx`/`App.test.tsx`.
- Shopping list (`backend/app/services/shopping_list_service.py`,
  `backend/app/repositories/shopping_item_repository.py`,
  `020_Shopping_List`) — add/check-off/remove shopping items with an
  optional, clearable quantity. Reuses `019_Todo`'s repository/service/
  API *pattern* exactly, but is deliberately **not** a shared "list
  item" model with `todos` — a shopping item's shape (name + optional
  quantity) and a to-do item's shape (title + optional due date) differ
  enough that sharing a table would mean dead-weight columns on every
  row. This decision was made explicitly, not by reflexively
  copy-pasting `019` — see `020`'s own "Precondition check".
- `shopping_items` is the **sixth** real database table (migration
  `0006_create_shopping_items_table.py`, straight-line continuation of
  `019`'s `0005`), reusing `reminders`'/`alarms`'/`todos`' surrogate
  integer primary key convention. `get_all()` orders unchecked items
  before checked ones (each group in insertion order) — a
  shopping-specific ordering choice, distinct from `todos`' `due_at`
  ordering.
- `GET`/`POST`/`GET/{id}`/`PATCH`/`DELETE /api/v1/shopping-list[/{id}]`
  — same partial-update shape every prior feature here established;
  `quantity` is clearable the same way `019`'s `due_at` is.
- The first real intent wired into `015_Intent_Router` since
  `034_Search`'s own built-in: `add_to_shopping_list` recognizes "add X
  to the/my shopping list", extracts the item name via a real
  capture-group regex (unlike `search`'s prefix-strip extraction, since
  the item name sits *between* two trigger phrases), and creates a real
  item through the shopping list service. Because this intent — unlike
  `search` — has genuine DB-backed state to write, `app/main.py` gained
  `_make_add_shopping_item_resolver`, a fresh-DB-session-per-call
  resolver mirroring `who_are_you`'s own `get_app_name` resolver rather
  than `search`'s cached-service-reference one.
- A real Dashboard `ShoppingListWidget` (list, create, inline edit,
  check-off, delete) replaces that widget's placeholder — checked items
  sink below unchecked ones rather than either group disappearing.
  Doesn't poll, same reasoning as `019_Todo`'s widget.
- Backend tests: `test_shopping_item_repository.py`,
  `test_shopping_list_service.py` (unit — 100% coverage on every new
  module), extended `test_migrations.py`, extended
  `test_builtin_intents.py` (the new intent's matching/extraction/error
  handling, including a false-match guard), `test_shopping_api.py`
  (integration, including a real-app proof that a routed voice utterance
  creates a real, retrievable item), extended `test_intent_api.py`.
  Frontend: `ShoppingListWidget.test.tsx`, extended
  `DashboardPage.test.tsx`/`App.test.tsx`.
- Todos (`backend/app/services/todo_service.py`,
  `backend/app/repositories/todo_repository.py`, `019_Todo`) —
  create/list/update/delete/complete to-do items with an optional,
  clearable due date. Reuses `017_Reminders`'/`018_Alarms`' repository/
  service/API pattern and Alembic setup exactly, but — a deliberate,
  explicitly-documented scope decision (see `019`'s own "Precondition
  check") — does **not** register a scheduler job or depend on
  `NotificationSink`: a to-do's due date is for the user's own
  sorting/overdue display only, never an active notification. `017`'s
  own "Non-goals" section had already anticipated and ruled this out
  from its side.
- `todos` is the **fifth** real database table (migration
  `0005_create_todos_table.py`, straight-line continuation of `018`'s
  `0004`), reusing `reminders`'/`alarms`' surrogate integer primary key
  convention. `due_at` is nullable and explicitly clearable — `PATCH
  {"due_at": null}` distinguishes "clear it" from "leave it unchanged"
  (field omitted) via Pydantic's `model_fields_set`, a first for this
  app's partial-update endpoints (every prior nullable field was
  write-once or non-clearable).
- `GET`/`POST`/`GET/{id}`/`PATCH`/`DELETE /api/v1/todos[/{id}]` — same
  partial-update shape `017`/`018`/`008` already established.
- A real Dashboard `TodoWidget` (list, create, inline edit, complete,
  delete, an "Overdue" badge for past-due incomplete items) replaces
  that widget's placeholder. Unlike `RemindersWidget`, it doesn't poll —
  `useTodos.ts`'s own module docstring explains why: nothing but this
  same client's own mutations ever changes a to-do item's state, so
  refetching after each call is already the complete picture.
- Backend tests: `test_todo_repository.py`, `test_todo_service.py` (unit
  — 100% coverage on every new module), extended `test_migrations.py`,
  new `test_todos_api.py` (integration). Frontend: `TodoWidget.test.tsx`,
  extended `DashboardPage.test.tsx`/`App.test.tsx`.
- Alarms (`backend/app/services/alarm_service.py`,
  `backend/app/core/alarms/runtime.py`, `018_Alarms`) — create/list/
  update/delete/enable-toggle recurring alarms (weekday schedule + time
  of day), each firing via a **second** recurring scheduler job that
  shares the scheduler instance and `NotificationSink` interface `017`
  established, without duplicating either.
- Unlike a reminder's single absolute UTC instant, an alarm's "time of
  day" is deliberately **server/device local wall-clock time**
  (`app/domain/alarms.py`'s `is_alarm_due`, never UTC) — this app has no
  per-user timezone concept, and a self-hosted assistant's own local
  clock is the correct reference for a recurring alarm, the same way a
  physical alarm clock works. This choice also resolves DST transitions
  correctly with no timezone-aware arithmetic: `datetime.now()` on a
  correctly-configured OS already reflects the local clock's DST jump.
- `alarms` is the **fourth** real database table (migration
  `0004_create_alarms_table.py`, on top of `017_Reminders`'s `0003`) —
  `days_of_week` stored as a comma-separated string, parsed/serialized by
  `backend/app/repositories/alarm_repository.py`.
- `backend/app/core/scheduler.py` now runs a second recurring job,
  `alarms-check-due` (`ALARM_CHECK_INTERVAL_SECONDS`, default 15s —
  tighter than reminders', since alarms have a stricter timeliness
  expectation), alongside `reminders-check-due`, both on the same shared
  scheduler instance. `ALARM_GRACE_PERIOD_SECONDS` (default 300s) bounds
  how late a missed alarm can still fire after a backend outage — unlike
  a reminder, which should still notify however late.
- A new `AlarmNotificationSink` (`backend/app/core/notifications/alarm_sink.py`)
  is a **second** implementation of `017`'s `NotificationSink` Protocol:
  always logs, and — when `013`'s `TtsRuntime` is available —
  additionally synthesizes and plays a spoken announcement out loud via
  a new `backend/app/core/voice/audio_output.py` (the output-side
  counterpart to `011`'s `MicrophoneAudioSource`, same lazy-import/
  fail-soft pattern, reusing the already-opt-in `sounddevice`/`numpy`
  voice extras — no new dependency introduced).
- `GET`/`POST`/`PATCH`/`DELETE /api/v1/alarms[/{id}]` — "enable/disable"
  is `PATCH {"enabled": ...}`, the same partial-update shape `017`'s
  `{"completed": true}` established.
- A real Dashboard `AlarmsWidget` (list, create, inline edit,
  enable-toggle, delete, a weekday-toggle recurrence editor) is a fresh
  grid tile — no prior placeholder existed for alarms.
- Backend tests: `test_alarms_domain.py` (recurrence logic, including
  dedicated DST-transition coverage for both "spring forward" and "fall
  back"), `test_alarm_repository.py`, `test_alarm_service.py`,
  `test_alarm_runtime.py` (including a real-scheduler-tick test),
  `test_audio_output.py`, `test_alarm_sink.py` (unit — 100% coverage on
  every new module), extended `test_migrations.py`, new
  `test_alarms_api.py` (integration, including a real-app
  due-check-sweep proof). Frontend: `AlarmsWidget.test.tsx`, extended
  `DashboardPage.test.tsx`/`App.test.tsx`.
- Reminders (`backend/app/services/reminder_service.py`,
  `backend/app/core/reminders/runtime.py`, `017_Reminders`) — create/
  list/update/delete/complete reminders, each firing at a scheduled time
  via the scheduler's **first real job**. Starts Phase 4 (Productivity).
- `backend/app/core/scheduler.py` (wired since `001_Project_Setup`, idle
  ever since) now runs `ReminderRuntime`'s recurring due-check sweep
  (`REMINDER_CHECK_INTERVAL_SECONDS`, default 30s) — a poll-based sweep
  against the durable `reminders` table, not one APScheduler job per
  reminder, so restart-survival comes from the table itself rather than
  needing APScheduler's own persistent jobstore. Closes
  `BACKLOG.md`'s "Before Phase 4" tracked item.
- `reminders` is the **third** real database table (migration
  `0003_create_reminders_table.py`, on top of `033_Context_Memory`'s
  `0002`) — `008_Settings` and `033_Context_Memory` already claimed
  first/second ahead of schedule, so this genuinely is Phase 4's own
  first new table, and the first with a surrogate integer primary key
  (a reminder has no natural unique key of its own).
- Each due reminder is delivered via a new `NotificationSink` interface
  (`backend/app/domain/notifications.py`) that `029_Notifications`
  (unstarted) will later implement for real — `017` ships
  `LoggingNotificationSink` (`backend/app/core/notifications/logging_sink.py`,
  logs at INFO level) as an honest stand-in, not a finished feature.
- `GET`/`POST`/`PATCH`/`DELETE /api/v1/reminders[/{id}]` — "complete" is
  `PATCH {"completed": true}`, the same partial-update shape
  `008`/`033` already established, not a separate endpoint.
- A real Dashboard `RemindersWidget` (list, create, inline edit,
  complete, delete, a "Notified" badge once a reminder's `fired_at` is
  set) replaces that widget's placeholder — polls every 5s so a fired
  reminder shows up without a manual reload.
- `remind_at` must be timezone-aware (rejected with `422` otherwise,
  normalized to UTC on acceptance) — the Dashboard's
  `<input type="datetime-local">` is converted to a real UTC ISO string
  client-side via the browser's own local-timezone knowledge, so the
  backend never has to guess or maintain a per-user timezone setting.
- Backend tests: `test_reminder_repository.py`, `test_reminder_service.py`,
  `test_reminder_runtime.py` (including a real-scheduler-tick test, not
  just the sweep function called directly), `test_logging_notification_sink.py`
  (unit — 100% coverage on every new module), extended `test_migrations.py`,
  new `test_reminders_api.py` (integration, including a real-app
  due-check-sweep proof). Frontend: `RemindersWidget.test.tsx`, extended
  `DashboardPage.test.tsx`/`App.test.tsx`. E2E:
  `tests/e2e/reminders.spec.ts` — the create-and-fire happy path against
  a real (sped-up for this test run only) scheduler.
- Verified against a real backend process restart — not just a test —
  that a fired reminder's state and the scheduler's re-registered job
  both survive.
- Search (`backend/app/services/search_service.py`,
  `backend/app/core/search/searxng_provider.py`, `034_Search`) — a web
  search capability wired into `015_Intent_Router` (a new `search`
  built-in intent — "search for"/"look up"/"look for"/"google") and a
  real Dashboard `SearchWidget`. **Closes Phase 3 (AI & Context)** —
  `015`/`016`/`033`/`034` are all now done.
- Backed by a self-hostable SearXNG instance, not a paid/free-tier
  commercial search API or DuckDuckGo's Instant Answer API (both
  considered and rejected — see `034`'s own "Provider decision" for the
  full licensing/rate-limit analysis). SearXNG needs no API key, imposes
  no query quota of its own, and is only ever called over plain HTTP
  (never installed, bundled, or linked), so its AGPL-3.0 license doesn't
  attach to this codebase — a fundamentally different relationship than
  `013_Text_To_Speech`'s real piper-tts GPL concern.
- Deliberately **web search only** — in-app search over notes/todos/
  reminders was explicitly ruled out of scope, since that Phase 4 content
  doesn't exist yet to search over (see `034`'s "Scope decision").
- Opt-in via `SEARCH_PROVIDER_URL` (unset by default, env-only, not
  DB-overridable, alongside `SEARCH_MAX_RESULTS`/`SEARCH_TIMEOUT_SECONDS`)
  — unset means `GET /api/v1/search/status` reports unavailable, and both
  `POST /api/v1/search` (`503`) and the `search` intent (a friendly
  message) fail soft, the same discipline `011`-`013`'s voice pipeline
  established. `httpx` is now a base runtime dependency (not just a
  dev/test one) — a pure-Python HTTP client, no native library, so unlike
  the voice pipeline this has no `pip install '.[voice]'`-style package
  opt-in, only a configuration one.
- `SearchService`/`SearxngSearchProvider` have no `main.py`/`app.state`
  lifecycle beyond being constructed once (no DB dependency, no
  background task) — `register_builtin_intents` gained a
  `get_search_service` resolver mirroring `who_are_you`'s own
  `get_app_name` pattern, so a test can swap the configured provider
  after `create_app()` and have both the REST endpoint and the "search"
  intent pick it up.
- Backend tests: `test_searxng_provider.py`, `test_search_service.py`
  (unit — 100% coverage on every new module, via `httpx.MockTransport`,
  never a real network call), extended `test_builtin_intents.py` and
  `test_intent_api.py`, new `test_search_api.py` (integration). Frontend:
  `SearchWidget.test.tsx`, extended `DashboardPage.test.tsx`.
- Context Memory (`backend/app/services/context_memory_service.py`,
  `backend/app/repositories/context_memory_repository.py`,
  `033_Context_Memory`) — durable, cross-session storage for user
  preferences learned over time and recurring patterns, retrievable by
  the intent router and other features needing personalization via a new
  REST API (`GET`/`PUT`/`DELETE /api/v1/context[/{key}]`,
  `DELETE /api/v1/context` to forget everything). `ContextMemoryService`
  exposes a small verb-based API — `remember`/`recall`/`recall_all`/
  `forget`/`forget_all`.
- **The second real database table** (`context_facts`, migration
  `0002_create_context_facts_table.py`, on top of `008_Settings`'
  `0001_create_settings_table`) — and, correcting an earlier roadmap
  assumption, it landed in Phase 3, not Phase 4. Durable "preferences
  learned over time" is, by definition, data that must survive a restart
  — unlike `016_Session_Memory`'s deliberately in-memory store. Flagged
  and decided explicitly (see `033`'s own "Precondition check" section),
  mirroring `008_Settings`' original ahead-of-schedule call for the first
  table.
- Applies the data-minimization guidance in
  `docs/architecture/06_SECURITY.md`: `value`/`source` are bounded
  (≤1000/≤64 chars), there is no automatic bulk-copying from `016`'s
  conversation history into durable facts, and `GET /api/v1/context`
  (list everything stored) plus the two `DELETE` endpoints mean nothing
  is retained that can't be inspected or erased through the same API that
  wrote it.
- No `main.py`/`app.state` changes — `ContextMemoryService` is constructed
  fresh per request via a new `get_context_memory_service` FastAPI
  dependency, the same shape as `get_settings_service`; unlike
  `016_Session_Memory`, there's no in-process singleton to wire into the
  app's lifecycle.
- Backend tests: `test_context_memory_repository.py`,
  `test_context_memory_service.py` (unit — 100% coverage on every new
  module), two new `test_migrations.py` cases (the `0002` revision
  upgrades/downgrades independently of `0001`), and
  `test_context_api.py` (integration — full REST surface, validation,
  OpenAPI coverage, and a test-only intent handler proving retrievability
  by the router without shipping a new built-in intent).
- Session Memory (`backend/app/services/session_memory_service.py`,
  `backend/app/domain/session_memory.py`, `016_Session_Memory`) — gives
  `015_Intent_Router`'s router short-term conversational context: recent
  turns and the most recently matched intent, per session, bounded by a
  max-turns cap (default 10, `SESSION_MEMORY_MAX_TURNS`) and an
  inactivity TTL (default 300s, `SESSION_MEMORY_TTL_SECONDS`) evicted
  lazily on next access — no background sweep task. Both are env-only
  deployment knobs, not DB-overridable.
- **Explicitly in-memory, per-process — not the second real DB
  model/migration.** `016`'s own feature doc's "Persistence decision"
  section states why: durable, cross-session memory is a genuinely
  different feature (`033_Context_Memory`, not started), not a reason to
  pull Phase 4's first-new-model-on-top-of-Alembic milestone forward. A
  backend restart clearing conversational context is expected, documented
  behavior.
- `IntentRouterService` optionally takes a `SessionMemoryService` and now
  accepts `route(text, *, session_id=DEFAULT_SESSION_ID)`; every call —
  matched, unmatched, or a raising handler's fallback response — is
  recorded after routing, when a session memory store is wired in.
  Behavior is byte-for-byte unchanged from `015` when none is supplied.
- `POST /api/v1/intent/route` gained an optional `session_id` field
  (default `"default"`, validated non-blank/≤128 chars) so a caller can
  thread multiple independent conversations through the same endpoint.
  The event-bus (voice) input path is unchanged — it always lands in the
  same default session, since there's exactly one ambient conversation
  stream from the device's own microphone.
- Backend tests: `test_session_memory_service.py` (unit — recording/
  reading turns, max-turns eviction, active-intent tracking, TTL eviction
  via an injectable fake clock, `clear_session`), extended
  `test_intent_router_service.py` and `test_intent_api.py` (session
  threading through both input paths) — 100% coverage on every new
  module.
- Intent Router (`backend/app/core/intent/`, `backend/app/services/
  intent_router_service.py`, `015_Intent_Router`) — starts Phase 3 (AI &
  Context). Accepts utterances from two independent input paths, stated
  explicitly per this feature's own precondition: the existing
  `transcription_events` bus (`012_Speech_To_Text`'s automatic output,
  itself fed by real wake detection or `011`'s push-to-talk fallback) and
  a new `POST /api/v1/intent/route` (typed text — no microphone or `voice`
  extras needed, used by every one of this feature's own tests). Both
  converge on the same `IntentRouterService.route()` call.
- `IntentRouterService.register(IntentHandler(name, matcher, handle))` is
  the entire extension contract Phase 4/5 features will use to add real
  intents later without touching this router's core. Ships with three
  built-in handlers purely to prove the router end-to-end — `greeting`,
  `what_time_is_it`, `who_are_you` (resolves the assistant's current,
  possibly-renamed `app_name` fresh on every call, not once at startup).
- Routing is rule/keyword-based (substring match against a normalized
  utterance), not an on-device LLM — a deliberate, documented trade-off
  (see `015`'s own "Routing approach" section): zero resource cost and no
  new dependency vs. no paraphrase generalization, recommended to revisit
  once Phase 4/5 intents reveal real NLU needs, not speculatively now.
- `app/core/intent/events.py`'s `IntentRoutedEvent`/`intent_events` bus is
  the next-stage handoff contract (mirrors `stt_events.py`'s own shape) —
  nothing subscribes to it yet; `014_Conversation_UI`'s transcript-echo
  behavior is deliberately unchanged by this feature (a future feature can
  wire a real reply in, not done here — see `015`'s Non-goals).
- `GET /api/v1/intent/status` for introspection (currently registered
  handler names).
- Backend tests: `test_intent_domain.py`, `test_intent_router_service.py`,
  `test_builtin_intents.py`, `test_intent_runtime.py` (unit — 100%
  coverage on every new module), `test_intent_api.py` (integration — both
  input paths, including publishing directly to the real, process-wide
  `transcription_events` bus through a full `create_app()`/`lifespan()`
  app, the same approach `test_wake_word_api.py`/`test_conversation_api.py`
  already use).
- Multilingual support (`frontend-dashboard/src/i18n/`, `032_Multilingual`)
  — closes Phase 2 (Voice Pipeline). Two parts:
  - **Backend**: no new mechanism — `031_Voice_Settings` already made
    `default_language` DB-overridable and wired it into real Whisper.cpp
    transcription. This feature adds test coverage proving it end-to-end
    for a second concrete language: `tests/unit/test_stt_runtime.py`
    parametrized over English/Spanish/Hindi, and a new
    `tests/integration/test_multilingual_api.py` proving a full Spanish
    configuration (`default_language`, `stt_model`, `tts_voice` together)
    round-trips through `GET`/`PATCH /api/v1/settings` and
    `GET /api/v1/config`.
  - **Frontend**: this dashboard's first i18n — checked for existing
    scaffolding first (none existed). A new `src/i18n/` module (English
    canonical dictionary, Spanish checked against it via `satisfies` so a
    missing key is a compile error) translates the *entire* UI — nav,
    theme toggle, health status, dashboard widgets, Settings (including
    `031`'s Voice section), onboarding, 404/error pages, and the full
    Conversation UI (`014`), including `useConversation.ts`'s dynamic
    status messages. Driven by the same `default_language` setting that
    drives STT — no separate "UI language" setting. `ClockWidget` now
    formats the time/date using the active locale's real `Intl` tag.
    `SettingsPage`'s TTS voice field suggests a couple of known-good Piper
    voices for whichever language is currently being configured.
    `useConversation.ts` reads translations via a ref, not a callback
    dependency — otherwise a language-setting change would tear down and
    reconnect the live voice-pipeline WebSocket.
  - Tests: `i18n.test.tsx` (new — locale resolution, fallback,
    interpolation, provider behavior), a new Spanish end-to-end test in
    `App.test.tsx` (dashboard, nav, and Settings all render in Spanish
    from one `default_language` setting), `greeting.test.ts`/
    `ClockWidget.test.tsx` updated for the locale-aware changes. Every
    other existing frontend test required no changes — the i18n context's
    default value is real English (not `undefined`, unlike `ThemeContext`
    which throws outside its provider), so untouched tests keep seeing
    the same English text as before.
- Voice Settings (`backend/app/core/config.py`, `frontend-dashboard/src/
  routes/SettingsPage.tsx`, `031_Voice_Settings`): extends `008_Settings`'s
  existing DB-override mechanism to the wake-word/STT knobs `011`/`012`
  had left env-only, rather than building a separate settings path.
  `wake_word_model` (which of the four pretrained openWakeWord models),
  `wake_word_sensitivity`, `stt_model` (a curated whisper.cpp subset —
  `tiny`/`tiny.en`/`base`/`base.en`/`small`/`small.en`; medium/large
  excluded, "desktop/server hardware only" per
  `docs/architecture/07_DEPLOYMENT.md`), and `default_language` are now
  genuinely DB-overridable via `GET`/`PATCH /api/v1/settings`, following
  `013`'s `tts_voice` precedent exactly. `default_language` now actually
  drives STT transcription (passed to `pywhispercpp`'s `Model(...,
  language=...)`, region subtag stripped at the point of use — "en-US"
  becomes "en") instead of sitting inert, and `GET /api/v1/config` reflects
  DB overrides for it too.
- A new "Voice" section on the existing Settings page (not a separate
  route) gives all seven voice-pipeline settings a UI control for the
  first time — including `wake_word_enabled`/`stt_enabled`/`tts_enabled`/
  `tts_voice`, which already existed server-side (`008`/`011`-`013`) but
  had no frontend control until now. `wake_word_enabled` is presented as
  "Always listening" vs. "Push-to-talk only" — the same toggle, framed for
  what it actually does. A new `components/ui/RangeField.tsx` primitive
  (mirroring `TextField`/`SelectField`'s conventions) renders wake-word
  sensitivity as a labeled, described range slider with a live percentage
  readout.
- Architectural change required to make this real (not just stored inertly
  until a restart nobody triggers correctly): `WakeWordRuntime`/
  `SttRuntime` move `model_name`/`sensitivity`/`language` from constructor
  parameters to `start()` parameters — the same deferral `013` already
  established for `TtsRuntime`'s `voice`, necessary because a DB-resolved
  value can't be baked into a constructor called before the database is
  reachable.
- Incidental fix found via manual QA against a real dev backend with the
  `voice` extras actually installed and exercised (previously unreachable
  by this repo's fixture-driven tests): `WakeWordRuntime.start()` never
  cleared `self._reason` on its success path, so `GET /api/v1/wake-word/
  status` could report `listening: true` alongside a stale "not started
  yet" reason.
- Backend tests: `test_config.py` (new `WakeWordModel`/`SttModel` enum
  coverage), `test_settings_service.py`/`test_settings_api.py`/
  `test_config_api.py` (new + updated for the four new fields),
  `test_voice_runtime.py`/`test_stt_runtime.py` (updated for the
  `start()`-parameter refactor, plus new tests for the BCP-47-to-whisper
  language derivation). Frontend: `RangeField.test.tsx` (new),
  `SettingsPage.test.tsx` (rewritten around a full `SettingsResponse`
  fixture, plus new tests per voice-section control).
- Conversation UI (`backend/app/core/voice/conversation.py`,
  `frontend-dashboard/src/routes/ConversationPage.tsx`,
  `014_Conversation_UI`): the visible front-end for the wake-word -> STT ->
  TTS pipeline. A new `GET /api/v1/ws/conversation` WebSocket — the API
  guidelines' first real WebSocket feature — pushes a `status` snapshot on
  connect plus `listening_started`/`transcript` events as the existing
  `011`/`012` event buses fire, with **no changes** to those modules. A new
  `/conversation` dashboard route shows a live transcript and a
  listening/thinking/speaking state indicator (`role="status"
  aria-live="polite"`, screen-reader announceable) plus a push-to-talk
  button (the existing `POST /api/v1/wake-word/trigger` fallback). A
  "listening" turn that never produces a transcript (STT unavailable, or
  genuine silence) times out client-side after 20s back to idle with an
  explanatory message, instead of leaving the UI and the push-to-talk
  button stuck indefinitely — caught via manual QA against a real dev
  backend with the `voice` extras not installed.
- Since `015_Intent_Router` hasn't started, there's no real assistant reply
  yet — the frontend echoes each transcript back through
  `POST /api/v1/tts/speak` to exercise listening -> thinking -> speaking
  end-to-end, clearly labeled ("You said:" / "Assistant said:") rather than
  pretending to be a real conversation. `013`'s request-driven TTS design
  is unchanged: the frontend calls `synthesize()` via HTTP directly, the
  backend never triggers TTS itself.
- No browser microphone access anywhere in this feature — the assistant's
  microphone is the server/device's own audio input (per `011`'s design);
  the dashboard is a remote control/monitor for it. Combined with using
  only standard `WebSocket`/`fetch`/`HTMLAudioElement` APIs, this is fully
  platform-agnostic: identical behavior on Raspberry Pi/Linux/Windows/
  Docker and in Chromium/Firefox/WebKit, desktop or mobile.
- Backend tests: `tests/unit/test_conversation_runtime.py` (fake buses/
  connections), `tests/integration/test_conversation_api.py`
  (`TestClient.websocket_connect` through the real app, same fail-soft
  pattern `011`-`013` already exercise). Frontend tests: `useConversation`
  (fake `WebSocket`/`Audio`), the three new presentational components, and
  `ConversationPage`; `App.test.tsx`/`MobileNav.test.tsx` updated for the
  new nav item. E2E: `tests/e2e/conversation.spec.ts` — fully
  network-mocked (`page.routeWebSocket` + `page.route`), so it needs no
  `voice` extras or real hardware, and runs cross-browser plus a mobile
  viewport (`chromium`/`firefox`/`webkit`/`mobile-chrome`, scoped via
  `playwright.config.ts`'s per-project `testMatch` so the existing
  shared-backend `smoke.spec.ts` stays chromium-only).
- Text-to-speech (`backend/app/core/voice/tts_*.py`, `013_Text_To_Speech`):
  an **opt-in** Piper integration (`piper-tts`, added to the same `voice`
  extras group `011`/`012` introduced), architecturally the odd one out
  among the three voice-pipeline features so far — request-driven, not
  event-driven: `TtsRuntime.synthesize(text) -> bytes` is a plain call any
  backend code can make, exposed over HTTP as `POST /api/v1/tts/speak`
  (returns `audio/wav`; `503` with a reason when unavailable, `422` for
  blank/over-length input) alongside `GET /api/v1/tts/status`.
- **Licensing note, flagged and confirmed with the project owner before
  writing any code**: the actively-maintained `piper-tts` package is
  GPL-3.0-or-later (the original MIT `rhasspy/piper` is archived/
  unmaintained since Oct 2025) — a different situation from `011`'s
  OpenWakeWord, where only the model *weights* carry a restrictive
  license, not the code. Mitigated the same way every optional ML
  dependency in this pipeline is: listed only in the opt-in `voice` extras
  group, never bundled or distributed by this repo.
- Offline-first voice provisioning: a voice's `.onnx` file is downloaded
  once via `python -m piper.download_voices` on first use and cached under
  `TTS_MODELS_DIR` (inside the existing `backend-data` Docker volume, so it
  survives container restarts) — every later startup needs no network.
  `en_US-lessac-low` is the default (Piper's low quality tier, 3-5x faster
  than high on constrained hardware — documented trade-off in
  `docs/architecture/07_DEPLOYMENT.md`, sourced from community benchmarks,
  not measured on physical Pi hardware).
- `tts_voice` is a new DB-managed setting that, unlike `wake_word_model`/
  `stt_model`'s env-only deployment knobs, is genuinely DB-overridable via
  `PATCH /api/v1/settings` — following `app_name`/`default_theme`'s
  pattern instead, since voice selection is a real per-deployment
  preference ("voice selection exposed via Settings" was an explicit
  deliverable). New `tts_enabled` setting mirrors `wake_word_enabled`/
  `stt_enabled`, independent of both.
- Backend tests: `tests/unit/test_tts_runtime.py` (fake-engine-driven;
  asserts returned audio is *structurally* valid WAV, not a subjective
  quality check, per this feature's test-plan constraint; reuses `012`'s
  synthetic WAV fixture as canned engine output), `tests/integration/test_tts_api.py`
  (including a real end-to-end success test — unlike `011`/`012`, which
  only needed to test the unavailable path at the integration level, this
  one swaps in a fake engine before the app's lifespan runs and asserts a
  full HTTP round-trip: 200, `audio/wav`, valid WAV bytes). Existing
  settings tests updated for the two new fields.

No intent routing or conversation UI (`014`/`015`, not started) — this is
the third and final planned voice-pipeline stage for Phase 2's core trio.
See `docs/features/013_Text_To_Speech.md` (Status: Done).

- Speech-to-text (`backend/app/core/voice/stt_*.py`, `012_Speech_To_Text`):
  an **opt-in** whisper.cpp integration (`pywhispercpp`, added to the same
  `voice` extras group `011_Wake_Word` introduced) that subscribes to
  `011`'s `wake_word_events` bus with **no changes to `011`'s code** —
  `SttRuntime` opens a fresh microphone capture after any wake event
  (audio-triggered or push-to-talk), transcribes it off the event loop, and
  publishes a `TranscriptionEvent` (carrying the text and the triggering
  `WakeWordEvent`) via a new `transcription_events` bus —
  `015_Intent_Router`'s future integration point. Degrades gracefully
  (missing dependency, missing model, missing mic, or a mid-transcription
  crash) the same way `011` does; a capture in progress causes overlapping
  wake events to be dropped rather than queued or run concurrently (a real
  race condition — an early implementation set the "capturing" flag from
  inside the background task instead of synchronously in the callback,
  letting two rapid wake events both start a capture — fixed and covered by
  a dedicated test).
- Model sizing trade-off documented in `docs/architecture/07_DEPLOYMENT.md`:
  `STT_MODEL` defaults to `tiny.en` (~273MB RAM) — the only whisper.cpp size
  that fits inside `docker-compose.yml`'s existing 512m backend
  `mem_limit`; `base`/`small` are more accurate but need a raised limit,
  cited from whisper.cpp's own README, not benchmarked on physical Pi
  hardware (none was available this session, same honesty standard `011`
  set). whisper.cpp/its models are MIT-licensed — no non-commercial
  restriction, unlike `011`'s OpenWakeWord models.
- New `stt_enabled` DB-managed setting (`008_Settings` pattern, default
  `true`), independent of `wake_word_enabled` — an operator can run
  always-on wake detection without STT, or STT-only via push-to-talk.
- `GET /api/v1/stt/status` — no dedicated trigger endpoint: STT is driven
  purely by `POST /api/v1/wake-word/trigger`, since `SttRuntime` just
  subscribes to the bus that endpoint already publishes to.
- `tests/fixtures/sample_utterance.wav`: a synthetic (not real speech),
  checked-in 16kHz mono WAV fixture, satisfying "recorded sample audio
  fixtures, no live mic dependency in CI" — tests feed its frames through a
  fake STT engine to exercise the real audio-loading/framing/WAV-writing
  code paths without needing pywhispercpp or a microphone.
- Backend tests: `tests/unit/test_stt_events.py`, `test_stt_engine.py`
  (the WAV-writer helper, pure stdlib), `test_stt_runtime.py` (fixture-
  driven fakes; one test exercises the real `ImportError` fail-soft path
  since pywhispercpp is genuinely absent in CI), `tests/integration/test_stt_api.py`.
  Existing settings tests updated for the new response field.

No intent routing (`015`, not started) — this is the second voice-pipeline
stage only. See `docs/features/012_Speech_To_Text.md` (Status: Done).

- Wake-word detection (`backend/app/core/voice/`, `011_Wake_Word`): an
  **opt-in** OpenWakeWord integration (`pip install '.[voice]'` —
  `openwakeword`, `onnxruntime`, `sounddevice`, `numpy` — deliberately not
  a base dependency, since it's not guaranteed to have prebuilt wheels on
  every Raspberry Pi and needs a real microphone unavailable in CI/Docker
  Desktop on Windows). `WakeWordRuntime` (`app/core/voice/runtime.py`)
  degrades gracefully to a documented push-to-talk fallback
  (`POST /api/v1/wake-word/trigger`, always available) whenever the
  dependencies, model files, or a microphone aren't present — never
  crashes the backend. `GET /api/v1/wake-word/status` reports why.
  `app/core/voice/events.py`'s `wake_word_events` pub/sub bus is the
  `012_STT` handoff contract: a `WakeWordEvent` (with a short pre-roll
  audio buffer for real detections) is published on every wake, and `012`
  will subscribe to it without touching any code in this feature.
- `wake_word_enabled` (new DB-managed setting, `008_Settings` pattern,
  default `true`) toggles the wake-word runtime on/off via
  `GET`/`PATCH /api/v1/settings`, read once at startup. The *effective*
  wake phrase (`wake_word` on `/config`/`/settings`) is now derived as
  `"Hey {app_name}"` from the (possibly DB-overridden) assistant name
  instead of a static `"Hey Chintu"` default, unless an operator pins an
  exact phrase via the (now-optional) `WAKE_WORD` env var — closes a gap
  `008_Settings`-era tests already flagged.
- Resource-benchmark notes for wake-word detection added to
  `docs/architecture/07_DEPLOYMENT.md`'s new "Voice / Wake Word" section
  (Raspberry Pi sizing guidance, Docker/mic-passthrough platform
  limitations, model-download requirements) — sourced from the upstream
  project and community reports, not benchmarked on physical hardware by
  this feature (none was available).
- Backend tests: `tests/unit/test_voice_events.py`,
  `tests/unit/test_voice_runtime.py` (driven by small fake audio/engine
  implementations — no real hardware or ML model needed; one test
  exercises the real `ImportError` fail-soft path since the `voice`
  extras are genuinely absent in CI), `tests/integration/test_wake_word_api.py`.
  `pytest-asyncio` added as a dev dependency (no prior async test
  infrastructure existed in this repo). Existing settings/config tests
  updated for the new/changed response fields.

No STT/TTS/conversation pipeline — this is the first voice-pipeline stage
only. See `docs/features/011_Wake_Word.md` (Status: Done) and
`012_STT`/`013_TTS`/`014_Conversation` for what's still open on top of this.

- Configuration system (`backend/app/core/config.py`): typed, validated
  settings on top of the existing `pydantic-settings` base —
  `Environment` (`development`/`testing`/`production`) and `Theme`
  (`light`/`dark`/`system`) enums, new `WAKE_WORD`/`DEFAULT_THEME`/
  `DEFAULT_LANGUAGE` settings alongside the existing `APP_NAME`, non-blank/
  length validation on assistant-identity fields, BCP-47-style format
  validation on `default_language`, and a hard validation error for
  `app_env=production` + `debug=true` together (fails fast at startup
  instead of serving verbose tracebacks in production).
- `GET /api/v1/config`: read-only runtime configuration endpoint exposing
  the non-secret settings above via a Pydantic `response_model` — the first
  endpoint to use one (see `docs/architecture/04_API_GUIDELINES.md`).
- Backend tests: 19 new unit tests (`tests/unit/test_config.py`) covering
  defaults, env-var overrides, and every new validation rule; 3 new
  integration tests (`tests/integration/test_config_api.py`) for the new
  endpoint, including its OpenAPI schema.

No UI, AI, or reminders work included — config values only (wake word,
theme, language are settings a future feature reads/exposes, not the
wake-word engine, an AI router, or reminders themselves). See
`docs/features/008_Settings.md`, `009_Assistant_Onboarding.md`, and
`011_Wake_Word.md` for what's still open on top of this.

- Plugin framework (`backend/app/core/plugins.py`, `010_Plugin_Framework`):
  filesystem-based discovery under a new `PLUGINS_DIR` setting (each
  `<name>/plugin.py` exposing a module-level `plugin: Plugin` instance), a
  `Plugin` contract (`PluginMetadata` + optional router/`on_startup`/
  `on_shutdown`), and dynamic router registration mounting each enabled
  plugin at `/api/v1/plugins/{slug}` — no more hand-editing
  `api/v1/router.py` to add a plugin. See
  `docs/architecture/05_PLUGIN_SDK.md` for the full contract (trust model,
  discovery, versioning, fail-fast vs. fail-soft handling).
- New `ENABLED_PLUGINS` setting: a comma-separated allow-list of plugin
  slugs; empty/unset enables every discovered plugin (deliberately not
  deny-by-default like `CORS_ORIGINS` — see 05_PLUGIN_SDK.md's "Enabling /
  disabling").
- `GET /api/v1/plugins`: read-only list of discovered plugins (slug, name,
  version, enabled state).
- `docker-compose.yml`: read-only bind mount (`./plugins:/app/plugins:ro`)
  so plugins dropped into the host's `plugins/` are picked up without an
  image rebuild.
- Backend tests: 13 new unit tests (`tests/unit/test_plugins.py`) covering
  discovery, duplicate-slug failure, broken/invalid plugins being skipped,
  and version/allow-list gating; 10 new integration tests
  (`tests/integration/test_plugins_api.py`) covering the endpoint, mounted
  routing, a broken plugin not blocking startup, and lifespan startup/
  shutdown hooks including failure isolation.

- `plugins/hello-plugin`: a trivial reference plugin (one `GET /hello`
  route, no startup/shutdown behavior) proving the discovery/registration
  mechanism end-to-end on disk — not a real integration. Backend tests
  updated to reflect it: `GET /api/v1/plugins` now lists it by default and
  its route is exercised directly (`tests/integration/test_plugins_api.py`).

See `docs/features/010_Plugin_Framework.md` (Status: Done) and
`docs/features/041_Home_Assistant.md`/`042_Device_Control.md` for the real
integration plugins still planned on top of this extension point.

- Dashboard (`007_Dashboard`): the home route (`/`) is now a real
  widget-hosting screen instead of the diagnostic-only page it was.
  `components/dashboard/`: `WidgetCard` (shared glass-card + icon + `<h2>`
  shell every tile widget renders through), `GreetingWidget` (time-of-day
  greeting, names the configured assistant, re-evaluates every 60s),
  `ClockWidget` (live local time/date, updates every second), and
  `PlaceholderWidget` (generic "Coming soon" tile, reused for Weather/
  Reminders/To-do/Shopping List until each has a real feature). The
  existing `HealthStatus` check is unchanged, now one grid tile among
  several rather than the whole page. No new backend endpoint — reuses
  the already-fetched `app_name` and the existing `/api/v1/health` check;
  see `docs/SDS/01_UI/012_Dashboard.md`'s "Backend Design" for why a
  server-driven layout isn't built yet.
- `components/layout/PageContainer.tsx`: widened `max-w-2xl` → `max-w-5xl`
  so a multi-column widget grid has room; affects every page (404/error
  pages just get more side margin, no regression).
- `AppShellContext` gained `appName: string` (previously only `health`),
  so pages can use the already-computed assistant name directly.
- Frontend tests: 23 new/changed unit tests (`greeting.test.ts`,
  `WidgetCard.test.tsx`, `GreetingWidget.test.tsx`, `ClockWidget.test.tsx`,
  `PlaceholderWidget.test.tsx`, `DashboardPage.test.tsx` replacing
  `HomePage.test.tsx`) plus one new integration assertion in `App.test.tsx`.
- E2E: `tests/e2e/smoke.spec.ts` gained a test asserting the greeting and
  every widget tile render on a real page load.

- Settings (`008_Settings`): `app_name` and `default_theme` are now
  DB-backed and writable at runtime, via a new Settings page in the
  dashboard and `GET`/`PATCH /api/v1/settings`. **This is the app's first
  real persistence** — a `settings` key/value table (`backend/app/db/models.py`'s
  `SettingModel`) and Alembic (`backend/alembic/`), introduced ahead of the
  originally-planned Phase 4 (`017_Reminders`) because a Settings feature
  that can't durably persist a change isn't one — see
  `docs/architecture/03_DATABASE_DESIGN.md` for the full reasoning and
  `BACKLOG.md`'s "Resolved ahead of schedule". `GET /api/v1/health` and
  `GET /api/v1/config` now resolve through the same effective-settings
  layer, so an override is reflected everywhere, not just by the new
  endpoint.
- Backend: `domain/settings.py` (`SettingKey`, `EffectiveSettings`),
  `repositories/settings_repository.py`, `services/settings_service.py`,
  `api/v1/endpoints/settings.py`, `api/v1/deps.py` (new shared dependency
  providers) — the first real modules in what were previously empty
  `domain`/`services`/`repositories` packages. `core/validation.py`
  extracts the short-text validator `core/config.py` already had, now
  shared with the settings API schema.
- Migrations run as an explicit step before the app starts (`alembic
  upgrade head && <serve>`), not from inside FastAPI's lifespan — wired
  into `Makefile`'s `backend-dev`, the backend `Dockerfile`'s `CMD`, and
  `tests/playwright.config.ts`'s webServer command. See
  `docs/architecture/03_DATABASE_DESIGN.md`'s "Migrations" for why.
- Frontend: `components/ui/TextField.tsx`/`SelectField.tsx` (the first form
  primitives), `api/settings.ts`/`useSettings.ts`, `routes/SettingsPage.tsx`,
  a new "Settings" nav item/route.
- Backend tests: `test_validation.py`, `test_settings_repository.py`,
  `test_settings_service.py`, `test_migrations.py` (runs the real `alembic`
  CLI against a throwaway DB), `test_settings_api.py` (persistence
  round-trips, partial updates, validation, and the cross-endpoint
  consistency check against `/health`/`/config`). `tests/conftest.py`
  gained `make_test_client()`/`db_session` — every existing test that built
  its own `TestClient(create_app())` now goes through the former so no test
  can read or write the developer's real `backend/data/chintu.db`.
- Frontend tests: `TextField.test.tsx`, `SelectField.test.tsx`,
  `useSettings.test.ts`, `SettingsPage.test.tsx`, plus a navigation
  assertion in `App.test.tsx`. Two `MobileNav.test.tsx` focus-trap
  assertions updated for the new second nav item.
- E2E: a settings round-trip test (changes the assistant name, reloads,
  confirms it persisted, then restores the original value since this test
  drives the real dev database, not a sandboxed one).

**Known gap, not fixed here**: `ThemeProvider` doesn't consume the (now
writable) `default_theme` setting — only `localStorage`/OS preference.
Changing it via Settings persists correctly but has no visible effect on a
fresh browser's initial theme yet; tracked in `BACKLOG.md`. See
`docs/features/008_Settings.md` for what else is deliberately out of scope
(`wake_word`/`default_language`, per-user overrides, live cross-tab sync).

- Assistant Onboarding (`009_Assistant_Onboarding`): a first-run wizard
  (`/onboarding`, `routes/OnboardingPage.tsx`) walks a new user through
  naming the assistant and choosing a theme, both persisted through the
  existing `GET`/`PATCH /api/v1/settings` — no separate storage mechanism.
  Gated by a third managed setting, `onboarding_complete` (bool, defaults
  `false`), which needed **zero database migration** to add — just a new
  row in `008_Settings`'s existing generic key/value table, the
  extensibility it was designed for. **Not a one-time irreversible gate**:
  `/onboarding` is always a real, navigable route; a "Run setup again" link
  on the Settings page returns to it; `onboarding_complete` can be flipped
  back to `false` like any other setting. This closes Phase 0 — see
  `ROADMAP.md`'s Phase 0 table (`004_Backend_Core`'s two narrow remaining
  gaps are now tracked in `BACKLOG.md`, confirmed not blocking).
- `AppShell` now also fetches settings (`useSettings`) and redirects any
  route it wraps to `/onboarding` whenever `onboarding_complete` is
  `false`, once that fetch resolves (never mid-loading, never on a fetch
  error). `/onboarding` itself is a sibling of `AppShell` in the route
  tree, not one of its children, so it renders full-screen without
  sidebar/nav chrome and is never itself gated.
- Backend: `SettingKey.ONBOARDING_COMPLETE` (`domain/settings.py`),
  `SettingsService.update_onboarding_complete()`, and the corresponding
  field on `SettingsResponse`/`SettingsUpdate` — the only backend change
  this feature needed, exactly matching "backend support only if
  onboarding needs state beyond what Settings already persists."
- Backend tests: `onboarding_complete` cases added to
  `test_settings_service.py` and `test_settings_api.py` (default `false`,
  round-trips, can be flipped back, skip doesn't touch `app_name`/
  `default_theme`).
- Frontend tests: `OnboardingPage.test.tsx` (prefill from real current
  settings — never a hardcoded default —, get-started and skip both
  navigate to the dashboard, error states). `App.test.tsx`'s `fetch` mock
  became URL-aware (`/health` vs `/settings`) since `AppShell` now calls
  both; gained redirect-gate tests. `SettingsPage.test.tsx` gained a
  "Run setup again" link test and now needs a `MemoryRouter` wrapper.
- E2E: an onboarding happy-path test (redirect while incomplete, prefill,
  complete, land on dashboard with the new name visible, re-run via
  Settings), restoring original state afterward like the settings test.
  Needed `tests/global-setup.ts` (forces `onboarding_complete: true` once
  before the suite, since a never-configured DB defaults it `false` and
  would otherwise send every other test to the onboarding wizard) and
  `test.describe.configure({ mode: 'serial' })` in `smoke.spec.ts` (the
  onboarding test's temporary flip to `false` would otherwise race with
  other tests' page loads under `fullyParallel`).

### Fixed

- Found via manual QA of `014_Conversation_UI` against a real dev backend
  with the `voice` extras actually installed and exercised for the first
  time (previously unreachable by this repo's fixture-driven tests, which
  deliberately run without them):
  - `TtsEngine.synthesize()` (`013_Text_To_Speech`) passed a bare
    `io.BytesIO()` to Piper's `synthesize_wav()`, which calls
    `setframerate()`/`setsampwidth()`/`setnchannels()` on whatever it's
    given — crashed with `AttributeError` since `BytesIO` has none of
    those. Now wraps the buffer via `wave.open()` first.
  - `MicrophoneAudioSource` (`011_Wake_Word`) passed a numeric
    `VOICE_AUDIO_DEVICE` straight through as a string, but `sounddevice`
    only auto-resolves a *name* substring that way — a numeric device
    index (the only unambiguous way to pick a specific device when
    multiple host APIs expose near-identical names for the same physical
    mic, common on Windows) silently failed with "no usable audio input
    device". Now coerces a digit string to `int` first.

## [0.2.0] - 2026-07-09

**Foundation frozen.** UI Framework built, then reviewed twice (a UI-specific
pass and a full architecture review) and every approved, non-feature finding
from both fixed in the same release. No product feature (reminders, voice,
AI, plugins, media) has started — see [PROJECT_STATUS.md](PROJECT_STATUS.md)
and [REPO_HEALTH_REPORT.md](REPO_HEALTH_REPORT.md) for the frozen snapshot.

### Added

- UI Framework (`frontend-dashboard/`): application shell (`app/AppShell.tsx`)
  with a responsive sidebar (desktop) / drawer nav (mobile, focus-managed,
  Escape-to-close), routing via `react-router` (`app/router.tsx`, with a
  404 page and a route-level error boundary page), a reusable component
  library (`components/ui/`: `Button`, `Card`, `Spinner`, `Skeleton`,
  `EmptyState`, `Heading`, `Text`), design tokens and a `.glass` utility
  (`index.css`'s `@theme` block, Tailwind v4), and `lucide-react` icons.
  No dashboard widgets, weather, reminders, AI, or plugin content — shell
  and primitives only. See `docs/features/005_Frontend_Framework.md` and
  `docs/features/006_Theme_Engine.md`.

### Changed

Post-implementation review of the UI Framework — component duplication,
naming, theme consistency, accessibility, animation, and performance:

- Extracted `NavLinks` (shared by `Sidebar` and `MobileNav`) — the two had
  duplicated the nav-item rendering, and `MobileNav`'s copy was silently
  missing the focus ring `Sidebar`'s had.
- Added `LinkButton` and factored `Button`'s styling into `buttonStyles.ts`'s
  `buttonClasses()` — `NotFoundPage` and `ErrorPage` had each duplicated the
  same long button-styled `<Link>` className by hand.
- `ThemeToggle` now uses the `.glass` utility (was a slightly different,
  hand-typed translucent-blur recipe) and has a focus-visible ring (was
  missing — the only interactive control without one).
- `Card` now has its own built-in mount animation; `HealthStatus` no longer
  wraps it in a redundant `motion.div`.
- Added `<MotionConfig reducedMotion="user">` at the app root — every
  Framer Motion animation now respects `prefers-reduced-motion`.
- `MobileNav` now traps Tab focus while open (previously only set initial
  focus and closed on Escape — Tab could leave the drawer into the page
  behind it).
- Verified (not assumed) muted-text contrast empirically: 4.55:1 light /
  6.78:1 dark, both passing WCAG AA.

See [ROADMAP.md](ROADMAP.md) and [BACKLOG.md](BACKLOG.md) for what's planned
next.

Architecture Review follow-up (see `ARCHITECTURE_REVIEW_REPORT.md`'s
"Improvements, in priority order") — approved, non-feature items only:

- Added `eslint-plugin-import`'s `import/no-restricted-paths` to the frontend
  ESLint config, mirroring the backend's `import-linter`: `src/api` and
  `src/theme` can no longer import from `src/components`, `src/routes`, or
  `src/app`. Verified it catches a real violation (tested, then reverted)
  before wiring it in — including fixing the default resolver, which
  silently ignored every `.tsx` import until configured with the right
  extensions.
- Consolidated `MobileNav`'s backdrop and drawer-slide animations onto one
  shared `DRAWER_TRANSITION` constant so their durations can't drift apart.
- Reviewed `EmptyState` for redundant screen-reader announcement: icon is
  already `aria-hidden`, heading carries the accessible name — no code
  change needed. Real screen-reader testing still requires a human; not
  automatable here.
- Plugin extension point design and the remaining carried-forward backlog
  items (scheduler job registration, RPi/PowerShell hardware verification,
  security items) are out of scope for this pass — they're feature work or
  environment-blocked verification, not architecture refactors. Still
  tracked in [BACKLOG.md](BACKLOG.md).

## [0.1.0] - 2026-07-09

Foundation release: the monorepo scaffold, backend/frontend skeletons,
Docker, CI, and dev tooling are stable and verified. No product features
(reminders, voice, AI, plugins, media integrations) yet — see
[PROJECT_STATUS.md](PROJECT_STATUS.md) for the full picture.

### Added

- Monorepo scaffolding: `backend/`, `frontend-dashboard/`, `frontend-mobile/`,
  `shared/`, `plugins/`, `docker/`, `scripts/`, `tests/` (see
  [docs/features/001_Project_Setup.md](docs/features/001_Project_Setup.md)).
- Backend (`backend/`): FastAPI app factory, layered Clean Architecture
  folders (`api`, `core`, `domain`, `services`, `repositories`, `db`),
  environment-based configuration, structured logging, and a
  `/api/v1/health` endpoint. Ruff, Black, mypy (strict), and Pytest configured.
- Frontend dashboard (`frontend-dashboard/`): React + TypeScript + Vite,
  Tailwind CSS v4, Framer Motion, a dark/light theme provider, and a
  backend health-check view. ESLint, Prettier, and Vitest configured.
- `frontend-mobile/`, `shared/`, `plugins/` reserved as documented
  placeholders — no implementation yet.
- Docker: per-service `Dockerfile`s (multi-arch, Raspberry Pi-compatible)
  and a root `docker-compose.yml` running backend + frontend-dashboard
  together with a persisted SQLite volume.
- GitHub Actions CI (`.github/workflows/ci.yml`): backend suite on Linux and
  Windows, frontend suite on Linux.
- Root `Makefile` and cross-platform bootstrap scripts (`scripts/setup.sh`,
  `scripts/setup.ps1`).
- Cross-cutting Playwright end-to-end smoke suite (`tests/`), spanning
  backend + frontend together.
- Root and per-package `README.md` files, `LICENSE` (MIT), `.editorconfig`,
  `.gitignore`.

### Changed

- Post-setup architecture review: reconciled `docs/features/002`–`009`
  against what `001_Project_Setup` already delivered (marked done/partially
  done/not started, so future work doesn't duplicate or miss gaps).
- Wired APScheduler into the backend (`app/core/scheduler.py`, started/stopped
  via the FastAPI app's `lifespan`) — no jobs registered yet; scaffolding
  ahead of the first feature (Reminders/Alarms) that needs it.
- Added `import-linter` to enforce the `api -> services -> repositories ->
  domain` dependency direction in CI and `make lint` (verified it actually
  catches a violation before wiring it in).
- Added fixed Docker resource limits (`mem_limit`/`cpus`) to both services in
  `docker-compose.yml`, conservative for Raspberry Pi deployment.
