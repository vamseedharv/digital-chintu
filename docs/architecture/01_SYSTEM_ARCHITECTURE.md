# 01 System Architecture

Status: **Project Setup implemented** (see [docs/features/001_Project_Setup.md](../features/001_Project_Setup.md)). This
describes what's actually running today, with what's still planned called out explicitly.
See [PROJECT_STATUS.md](../../PROJECT_STATUS.md) for the current snapshot,
[ROADMAP.md](../../ROADMAP.md) for what's next, and
[DEPENDENCY_GRAPH.md](../../DEPENDENCY_GRAPH.md) for the full internal/external
dependency picture.

## Overview

```
frontend-dashboard (React + Vite, browser)
        |
        |  REST, JSON, CORS-restricted origin
        v
backend (FastAPI)
  api/v1        <- HTTP + WebSocket routes (router.py + endpoints/)
  core          <- config/logging/scheduler/plugins + the voice and intent pipelines
  services      <- application logic (settings, intent routing)
  repositories  <- data access (settings; otherwise empty)
  domain        <- entities/interfaces (settings, intent)
  db            <- SQLAlchemy engine/session/models
        |
        v
  SQLite file, migrated with Alembic (backend/alembic/)

frontend-mobile   -- placeholder only, framework not chosen (see its README)
plugins           -- extension point implemented (core/plugins.py); no real plugin dropped in yet
```

`GET /api/v1/ws/conversation` (`014_Conversation_UI`) is this API's first
WebSocket — see the Backend layer table below and
[04_API_GUIDELINES.md](04_API_GUIDELINES.md).

Both `frontend-dashboard` and `backend` also run as Docker containers, wired
together by the root `docker-compose.yml` (see [07_DEPLOYMENT.md](07_DEPLOYMENT.md)).

## Backend — Clean Architecture layering

`backend/app/` is organized so each layer only depends on the layer(s) below
it (no compiled/CI-enforced boundary yet — see "Known gaps" below):

| Layer | Path | Today |
|---|---|---|
| HTTP interface | `api/v1/` | `router.py` aggregates endpoint routers: `health.py` (liveness), `config.py` (read-only runtime configuration), `settings.py` (read/write settings), `plugins.py` (plugin introspection), `wake_word.py` (wake-word status + push-to-talk trigger), `stt.py` (speech-to-text status), `tts.py` (text-to-speech status + `POST /speak`), `conversation.py` (`GET /api/v1/ws/conversation` — this API's first real WebSocket, `014_Conversation_UI`), `intent.py` (`POST /intent/route` + `GET /intent/status`, `015_Intent_Router`), `context.py` (`GET`/`PUT`/`DELETE /context[/{key}]`, `033_Context_Memory`), `search.py` (`GET /search/status` + `POST /search`, `034_Search`), `reminders.py` (`GET`/`POST`/`PATCH`/`DELETE /reminders[/{id}]`, `017_Reminders`), `alarms.py` (`GET`/`POST`/`PATCH`/`DELETE /alarms[/{id}]`, `018_Alarms`). `deps.py` holds shared dependency providers (`get_settings_service`, `get_context_memory_service`, `get_reminder_service`, `get_alarm_service`). |
| Cross-cutting | `core/` | `config.py` (pydantic-settings, env-driven), `logging.py` (console + rotating file handler), `scheduler.py` (APScheduler instance, started/stopped via the app's lifespan — running two recurring jobs as of `018_Alarms`, `reminders-check-due` and `alarms-check-due`, both on the same shared instance), `plugins.py` (discovery, `Plugin` contract, dynamic router registration — see [05_PLUGIN_SDK.md](05_PLUGIN_SDK.md)), `voice/` — an opt-in local voice pipeline that always degrades gracefully: `011_Wake_Word`'s `events.py`/`audio.py`/`engine.py`/`runtime.py` (OpenWakeWord, event-driven), `012_Speech_To_Text`'s `stt_events.py`/`stt_engine.py`/`stt_runtime.py` (whisper.cpp, subscribes to `011`'s event bus without modifying it), `013_Text_To_Speech`'s `tts_engine.py`/`tts_runtime.py` (Piper — request-driven, a plain `synthesize()` call rather than a bus subscriber), `conversation.py` (`014_Conversation_UI` — bridges the wake-word/STT buses to the WS endpoint above), and `audio_output.py` (`018_Alarms` — the output-side counterpart to `audio.py`'s microphone capture, `play_wav_bytes()` lazily importing `sounddevice`/`numpy`) — see [docs/features/011_Wake_Word.md](../features/011_Wake_Word.md)/[012_Speech_To_Text.md](../features/012_Speech_To_Text.md)/[013_Text_To_Speech.md](../features/013_Text_To_Speech.md)/[014_Conversation_UI.md](../features/014_Conversation_UI.md)/[018_Alarms.md](../features/018_Alarms.md); `intent/` — `events.py`/`runtime.py` (`015_Intent_Router` — subscribes to `012`'s transcription bus, structured identically to `voice/`'s own event/runtime pairs but kept as its own top-level package since its input isn't audio-specific — see [015_Intent_Router.md](../features/015_Intent_Router.md)); `search/` — `searxng_provider.py` (`034_Search` — a plain HTTP client calling an external SearXNG instance, no event bus or lifecycle of its own; see [034_Search.md](../features/034_Search.md)); `reminders/` — `runtime.py` (`017_Reminders` — `ReminderRuntime` registers the scheduler's first recurring job, a due-check sweep; see [017_Reminders.md](../features/017_Reminders.md)); `alarms/` — `runtime.py` (`018_Alarms` — `AlarmRuntime`, structurally identical to `ReminderRuntime` but registering its own job/due-check logic on the same shared scheduler; see [018_Alarms.md](../features/018_Alarms.md)); `notifications/` — `logging_sink.py` (`017_Reminders` — `LoggingNotificationSink`, a stand-in for `029_Notifications`' eventual real delivery mechanism) and `alarm_sink.py` (`018_Alarms` — `AlarmNotificationSink`, a second `NotificationSink` implementation adding TTS+audio-playback delivery on top of the same logging baseline); `validation.py` (small validators shared across Pydantic models) |
| Application logic | `services/` | `settings_service.py` — resolves each managed setting's effective value (DB override or env default) and validates new values (`008_Settings`); `intent_router_service.py`/`builtin_intents.py` — intent registration/matching and the built-in intent set (`greeting`/`what_time_is_it`/`who_are_you` proof-of-concept from `015_Intent_Router`, `search` a real shipped capability from `034_Search`), the former now optionally recording into a `session_memory_service.py` (`SessionMemoryService`, `016_Session_Memory`) — an in-memory, per-process short-term conversational store, not DB-backed (see Database below); `context_memory_service.py` — `ContextMemoryService` (`033_Context_Memory`), durable cross-session facts, constructed fresh per-request like `settings_service.py` (no `app.state` singleton, unlike `session_memory_service.py`); `search_service.py` — `SearchService` (`034_Search`), validates queries and delegates to a pluggable `SearchProvider`, constructed once in `create_app()` like `session_memory_service.py` (no DB dependency, so no per-request `Depends` needed either); `reminder_service.py` — `ReminderService` (`017_Reminders`), validates reminder fields and finds/marks due reminders for the scheduler, constructed fresh per-request like `settings_service.py`; `alarm_service.py` — `AlarmService` (`018_Alarms`), validates alarm fields and applies the pure `is_alarm_due()` recurrence check to find/mark due alarms, constructed fresh per-request like `reminder_service.py` |
| Data access | `repositories/` | `settings_repository.py` — plain key/value reads and writes against the `settings` table; `context_memory_repository.py` — same shape against the `context_facts` table (`033_Context_Memory`); `reminder_repository.py` — CRUD plus due-reminder queries against the `reminders` table (`017_Reminders`); `alarm_repository.py` — CRUD against the `alarms` table, serializing `days_of_week` to/from a comma-separated string (`018_Alarms`) |
| Domain | `domain/` | `settings.py` — `SettingKey`, `EffectiveSettings` (eleven managed keys as of `031_Voice_Settings` — see [03_DATABASE_DESIGN.md](03_DATABASE_DESIGN.md) for the full list); `intent.py` — `IntentHandler`/`IntentRouteResult`/`normalize_text`/`phrase_matcher` (`015_Intent_Router`); `session_memory.py` — `ConversationTurn`/`DEFAULT_SESSION_ID` (`016_Session_Memory`); `context_memory.py` — `ContextFact` (`033_Context_Memory`); `search.py` — `SearchResult`/`SearchProvider`/`SearchProviderError` (`034_Search`); `reminders.py` — `Reminder` (`017_Reminders`); `alarms.py` — `Weekday`/`Alarm`/`is_alarm_due` (`018_Alarms` — the pure recurrence function, deliberately operating on server/device local wall-clock time, not UTC; see [018_Alarms.md](../features/018_Alarms.md)); `notifications.py` — `Notification`/`NotificationSink` (`017_Reminders` — the interface `029_Notifications` will later implement for real, and which `018_Alarms`' `AlarmNotificationSink` also implements) |
| Infrastructure | `db/` | `base.py` (SQLAlchemy `DeclarativeBase`), `session.py` (engine/session factory, `get_db()` FastAPI dependency), `models.py` (`SettingModel`, `ContextFactModel`, `ReminderModel`, `AlarmModel`) |

The app factory (`app/main.py`) wires config, logging, CORS middleware, the
`/api/v1` router, and the scheduler's start/stop (via a `lifespan` context
manager) together, and is the single entrypoint (`uvicorn app.main:app`).

## Frontend — composition

`frontend-dashboard/src/`:

- `theme/` — `ThemeProvider` + `useTheme`, class-based dark/light toggle
  persisted to `localStorage`, defaults to OS `prefers-color-scheme`.
- `api/` — `client.ts` (fetch wrapper + `ApiError`, plus `apiDelete` as of
  `017_Reminders`), `health.ts` (typed call), `useHealth.ts` (hook:
  loading/success/error state machine); `settings.ts`/`useSettings.ts`,
  `conversation.ts`/`useConversation.ts` follow the same shape for their
  own resources; `search.ts`/`useSearch.ts` (`034_Search`) adds a
  `queryState` alongside the usual `status` check, mapping a `503`
  response to a distinct `unavailable` state; `reminders.ts`/
  `useReminders.ts` (`017_Reminders`) polls every 5s so a reminder the
  scheduler just fired shows up without a manual reload (a stand-in for
  `029_Notifications`' eventual real push mechanism); `alarms.ts`/
  `useAlarms.ts` (`018_Alarms`) follow the identical polling shape for
  alarms.
- `components/ui/` — presentational primitives (`Button`, `LinkButton`,
  `Card`, `Spinner`, `Skeleton`, `EmptyState`, `Heading`, `Text`) that take
  state via props rather than fetching themselves.
- `components/layout/` — `Sidebar` (desktop nav), `MobileNav` (drawer nav,
  focus-trapped), `NavLinks` (shared by both so they can't drift out of
  sync), `PageContainer`.
- `components/` (top level) — feature components composed from the above
  primitives, e.g. `HealthStatus`, `ThemeToggle`.
- `components/dashboard/` — `WidgetCard` (shared tile shell) and the
  widgets built on it (`GreetingWidget`, `ClockWidget`,
  `PlaceholderWidget`, `SearchWidget` — `034_Search`'s real, functioning
  search box + results list, `RemindersWidget` — `017_Reminders`'s real
  list/create/inline-edit/complete/delete widget, `AlarmsWidget` —
  `018_Alarms`'s real list/create/inline-edit/enable-toggle/delete widget
  with a weekday-toggle recurrence editor, all real widgets, not
  placeholders) for the Dashboard route.
- `app/` — the composition root: `AppShell.tsx` (sidebar/drawer layout,
  skip-to-content link, header), `router.tsx` (`react-router` route table),
  `navigation.ts` (nav item list, consumed by `NavLinks`).
- `routes/` — page components rendered by the router: `DashboardPage` (the
  widget-hosting home screen — see [09_UI_DESIGN_SYSTEM.md](09_UI_DESIGN_SYSTEM.md)),
  `SettingsPage`, `OnboardingPage` (`009_Assistant_Onboarding` — a full-screen
  wizard, a sibling of `AppShell` in the route tree rather than one of its
  children, so it renders without sidebar/nav chrome), `NotFoundPage` (404),
  `ErrorPage` (route-level error boundary).
- `main.tsx` — mounts `RouterProvider` wrapped in `ThemeProvider` and
  `<MotionConfig reducedMotion="user">`; the header name and document title
  are driven by the backend's `app_name` (fetched via `useHealth` inside
  `AppShell`), not hardcoded.

`AppShell` also gates every route it wraps: it fetches settings
(`useSettings`) and redirects to `/onboarding` whenever `onboarding_complete`
is `false`, once that fetch actually resolves (never mid-loading, never on a
fetch error — see `app/AppShell.tsx`). `/onboarding` itself is never gated,
so it stays reachable after completion too (a "Run setup again" link on the
Settings page points there) — not a one-time irreversible flow.

The frontend's own import direction (`app`/`routes` → `components/layout` →
`components/ui` → `api`/`theme`) is enforced the same way the backend's is —
see "Known gaps" below.

## Configuration flow

Every runtime setting starts as an environment variable, typed and
validated by a single `pydantic-settings` model (`Settings` in
`backend/app/core/config.py`), read once and cached process-wide
(`@lru_cache def get_settings()`). Native dev reads `backend/.env`; Docker
Compose passes variables through from the repo-root `.env` (see
`docker-compose.yml`). Values are resolved when the process starts from its
environment, not baked in at build time (contrast the frontend's `VITE_*`
vars, inlined at build).

Four of these (`app_name`, `default_theme`, `wake_word`, and now
`tts_voice`) also have a DB-backed override layer on top (`008_Settings`, see
[03_DATABASE_DESIGN.md](03_DATABASE_DESIGN.md)): `app/services/settings_service.py`
resolves the *effective* value — the override if one exists, else the env
default — and every endpoint that reports these values
(`/health`, `/config`, `/settings`) reads through that same resolution, so
they can't disagree with each other. `PATCH /api/v1/settings` is the write
path; there's still no hot-reload of the underlying env vars themselves,
only of the settings this override layer manages.

Settings today:

| Setting | Env var | Type | Notes |
|---|---|---|---|
| App/assistant name | `APP_NAME` | `str` | Non-blank, ≤64 chars. Never hardcoded — flows to `/api/v1/health` and `/api/v1/config`, then the frontend header/tab title. **Now writable at runtime** via `PATCH /api/v1/settings` (env var is just the default before any override). |
| Environment profile | `APP_ENV` | `Environment` enum (`development`/`testing`/`production`) | Rejects unknown values. `production` + `debug=true` together is a validation error, not just a bad default. |
| Debug mode | `DEBUG` | `bool` | Defaults `False` regardless of profile — see [06_SECURITY.md](06_SECURITY.md). |
| Wake phrase | `WAKE_WORD` | `str \| None` | Optional exact-phrase pin. Left unset (default), the *effective* value reported by `/config`/`/settings` is derived as `"Hey {app_name}"` instead — see [011_Wake_Word](../features/011_Wake_Word.md). Decoupled from *which acoustic model* listens (`WAKE_WORD_MODEL`, env-only — OpenWakeWord's pretrained models don't include arbitrary names). |
| Default theme | `DEFAULT_THEME` | `Theme` enum (`light`/`dark`/`system`) | The system-wide default before any per-user override. **Now writable at runtime** via `PATCH /api/v1/settings` — but the frontend's `ThemeProvider` doesn't consume it yet (only `localStorage`/OS preference), a known gap tracked in [BACKLOG.md](../../BACKLOG.md). |
| Default language | `DEFAULT_LANGUAGE` | `str` | Validated as a BCP-47-style tag (`en`, `en-US`, `hi-IN`) — format only, no actual translation/i18n yet ([032_Multilingual](../features/032_Multilingual.md)). Env-only; not managed by 008_Settings. |
| Wake-word model, sensitivity, pre-roll, audio device | `WAKE_WORD_MODEL`, `WAKE_WORD_SENSITIVITY`, `WAKE_WORD_PREROLL_SECONDS`, `VOICE_AUDIO_DEVICE` | see `.env.example` | Deployment-level knobs for `011_Wake_Word`'s opt-in detection engine — env-only, same tier as `PLUGINS_DIR`. `VOICE_AUDIO_DEVICE` is shared with STT below. |
| STT model, utterance length | `STT_MODEL`, `STT_UTTERANCE_SECONDS` | see `.env.example` | Deployment-level knobs for `012_Speech_To_Text`'s opt-in whisper.cpp engine — env-only, same tier as the wake-word knobs. `STT_MODEL` defaults to `tiny.en`, the only size that fits `docker-compose.yml`'s 512m backend memory limit — see [07_DEPLOYMENT.md](07_DEPLOYMENT.md#speech-to-text). |
| TTS voice | `TTS_VOICE` | `str` | **Now DB-overridable**, unlike the wake-word/STT model knobs above — voice selection is a genuine per-deployment preference (`013_Text_To_Speech`'s deliverable), following `app_name`/`default_theme`'s pattern instead. Defaults to `en_US-lessac-low` (Piper's low quality tier — 3-5x faster than high). |
| TTS model cache dir | `TTS_MODELS_DIR` | `str` | Env-only infra path, same tier as `DATABASE_URL` — not exposed for DB override. |
| Session memory max turns, TTL | `SESSION_MEMORY_MAX_TURNS`, `SESSION_MEMORY_TTL_SECONDS` | `int`, `float` | Deployment-level knobs for `016_Session_Memory`'s in-memory short-term conversational store — env-only, same tier as the wake-word/STT knobs above; not a per-user preference. |
| Search provider URL, max results, timeout | `SEARCH_PROVIDER_URL`, `SEARCH_MAX_RESULTS`, `SEARCH_TIMEOUT_SECONDS` | `str \| None`, `int`, `float` | `034_Search`'s SearXNG instance config — env-only, unset by default (search disabled, fails soft everywhere). Not a per-user preference — choosing a search backend is a deployment decision. |
| Reminder scheduler check interval | `REMINDER_CHECK_INTERVAL_SECONDS` | `float` | `017_Reminders`' due-check sweep interval (default 30s) — env-only, same tier as the search/voice knobs above; not a per-user preference. |
| Alarm scheduler check interval | `ALARM_CHECK_INTERVAL_SECONDS` | `float` | `018_Alarms`' due-check sweep interval (default 15s, tighter than reminders' — alarms have a stricter timeliness expectation) — env-only, same tier as the reminder knob above. |
| Alarm late-firing grace window | `ALARM_GRACE_PERIOD_SECONDS` | `float` | `018_Alarms`' bound on how late a missed alarm can still fire after a backend outage (default 300s) — env-only, same tier as the reminder knob above. |
| CORS origins, log level/dir, DB URL, API prefix | see `.env.example` | — | Unchanged infrastructure settings. |

`GET /api/v1/config` exposes the non-secret subset of the above (app name,
wake word, default theme, default language, environment) — the same role
`/api/v1/health` already played for just `app_name`, generalized now that
there's more than one client-relevant setting. `app_name`, `default_theme`,
and `wake_word` reflect any DB-backed override; `default_language` is still
purely env-driven. (`tts_voice` is DB-overridable too but isn't part of
`/config`'s response shape — only `/api/v1/settings` exposes it, alongside
the other voice-pipeline settings.) `GET`/`PATCH /api/v1/settings`
(`008_Settings`) is the dedicated read/write surface for the managed
settings — see [03_DATABASE_DESIGN.md](03_DATABASE_DESIGN.md).

The settings domain also manages keys with no env-var counterpart at all:
`onboarding_complete` (`009_Assistant_Onboarding`), a bool defaulting to
`false` until explicitly set; and `wake_word_enabled`/`stt_enabled`/
`tts_enabled` (`011`/`012`/`013`) — all three bools defaulting to `true`,
independently gating each voice-pipeline runtime's startup (read once at
startup, not hot-reloaded — see
`docs/features/011_Wake_Word.md`/`012_Speech_To_Text.md`/`013_Text_To_Speech.md`).
None of these is in the table above because there's no "env-driven
default" concept for any of them, only the DB override.
`GET /api/v1/config`/`GET /api/v1/health` don't expose any of them (only
`GET /api/v1/settings` does); `onboarding_complete` is read purely by
`AppShell`'s onboarding-redirect gate.

## Known gaps (intentional, tracked for later features)

- ~~No WebSocket endpoint yet~~ — **closed**: `GET /api/v1/ws/conversation`
  (`014_Conversation_UI`) is the first, registered under `api/v1/` per this
  guideline. A future feature needing its own real-time push (e.g.
  notifications, live device state) registers its own endpoint the same
  way.
- ~~No database models/migrations~~ — **closed**: `008_Settings` introduced
  the first model (`SettingModel`, `db/models.py`) and Alembic together
  (`backend/alembic/`) — see [03_DATABASE_DESIGN.md](03_DATABASE_DESIGN.md)
  for why this happened ahead of the originally-planned Phase 4.
- ~~No import-boundary enforcement between layers~~ — **closed**: `import-linter`
  enforces `api -> services -> repositories -> domain` (one-way) via a
  `layers` contract in `backend/pyproject.toml`, run in CI and `make lint`.
  `core`/`db` are deliberately excluded from the ordering (cross-cutting
  infrastructure, importable by any layer).
- ~~No import-boundary enforcement on the frontend~~ — **closed**: ESLint's
  `import/no-restricted-paths` (`frontend-dashboard/eslint.config.js`) stops
  `src/api` and `src/theme` (cross-cutting, like backend's `core`/`db`) from
  importing `src/components`, `src/routes`, or `src/app` — the direction
  those UI layers already depended on by convention, now enforced in
  `make lint`.
- Plugin engine — **closed**: `backend/app/core/plugins.py` provides
  discovery, the `Plugin` contract, and dynamic router registration (see
  [05_PLUGIN_SDK.md](05_PLUGIN_SDK.md)); `plugins/` itself still has no
  real plugin dropped into it.
- Mobile client (`frontend-mobile/`) is a reserved path only — see its own
  `README.md`.

## Cross-platform

Both Dockerfiles use multi-arch base images (`python:3.12-slim`,
`node:22-alpine`, `nginx:alpine`), so the same `docker-compose.yml` runs
unmodified on Raspberry Pi (arm64/armv7), Linux, and Windows (Docker
Desktop). Native (non-Docker) dev is supported the same way on all three via
`scripts/setup.sh` / `scripts/setup.ps1`.
