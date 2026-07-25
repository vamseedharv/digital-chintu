# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Repository state

**Project Setup is complete** (see [docs/features/001_Project_Setup.md](docs/features/001_Project_Setup.md)): the monorepo scaffolding, backend skeleton, frontend skeleton, Docker, CI, and dev tooling all exist and are verified working. **Phase 0 is now fully closed** (001 through 009 all done — see [ROADMAP.md](ROADMAP.md)'s Phase 0 table). **Phase 1 (`010_Plugin_Framework`) is also done**: `backend/app/core/plugins.py` provides plugin discovery/registration, but no actual plugin exists yet. **Phase 2 is fully closed — `011_Wake_Word`, `012_Speech_To_Text`, `013_Text_To_Speech`, `014_Conversation_UI`, `031_Voice_Settings`, and `032_Multilingual`**: `backend/app/core/voice/` integrates OpenWakeWord, whisper.cpp, and Piper as a single opt-in capability (`pip install '.[voice]'`) — the backend always boots safely without it, degrading to a documented push-to-talk fallback (`POST /api/v1/wake-word/trigger`, which now also drives STT). `wake_word_events`/`transcription_events` are the event-bus handoff contracts `015_Intent_Router` (now done, see below) subscribes to; `013` is architecturally different — request-driven (`TtsRuntime.synthesize(text)`, also `POST /api/v1/tts/speak`), not event-driven, since any future feature needs to call it directly rather than react to a bus. Note: `piper-tts` (unlike the other two ML deps) is GPL-3.0-or-later, not MIT — flagged to and confirmed with the user before integrating, mitigated by keeping it strictly opt-in and never bundled, same as the CC-BY-NC-SA-4.0 OpenWakeWord models. **`014_Conversation_UI` is the visible front-end for that pipeline**: `backend/app/core/voice/conversation.py` bridges the same two event buses to a new `GET /api/v1/ws/conversation` WebSocket (the API guidelines' first real WS feature, no changes to `011`/`012`'s own modules) and a new `/conversation` dashboard route (`frontend-dashboard/src/routes/ConversationPage.tsx`) shows a live transcript plus a listening/thinking/speaking indicator. Since `015_Intent_Router` hasn't started, there's no real assistant reply yet — the frontend echoes each transcript back through `POST /api/v1/tts/speak` instead of inventing one; no browser microphone access anywhere (the assistant's mic is the server/device's own audio input, per `011`'s design). **`031_Voice_Settings` extends `008_Settings`'s DB-override mechanism to the voice pipeline**: `wake_word_model`, `wake_word_sensitivity`, `stt_model`, and `default_language` (previously env-only) are now DB-overridable via `GET`/`PATCH /api/v1/settings`, and a new "Voice" section on the existing Settings page (not a separate route) gives all seven voice settings — including `wake_word_enabled`/`stt_enabled`/`tts_enabled`/`tts_voice`, DB-backed since `011`-`013` but UI-less until now — an actual control. `default_language` now really drives STT transcription (`SttEngine`'s `language` param); `WakeWordRuntime`/`SttRuntime` moved `model_name`/`sensitivity`/`language` from constructor to `start()` params, the same deferral `013` used for `TtsRuntime`'s `voice`. **`032_Multilingual` closes the phase**: no new backend mechanism (test coverage confirms `default_language` drives real Whisper.cpp transcription for a second verified language, Spanish, alongside English) — the real work is this app's first frontend i18n, `frontend-dashboard/src/i18n/` (English canonical dictionary, Spanish checked against it at compile time), translating the *entire* dashboard UI — not just the voice pipeline — driven by that same `default_language` setting, no separate "UI language" concept. **Phase 3 (AI & Context) is now underway — `015_Intent_Router` is done**: `backend/app/services/intent_router_service.py` (registration + first-match-wins routing) and `backend/app/services/builtin_intents.py` (three built-ins — `greeting`, `what_time_is_it`, `who_are_you` — solely to prove the router end-to-end) sit behind a new `backend/app/core/intent/` package (`events.py`/`runtime.py`, mirroring `core/voice/stt_events.py`/`stt_runtime.py`'s shape but kept outside `voice/` since intent routing isn't audio-specific). It accepts input from either of two paths: subscribing to `012`'s `transcription_events` bus (automatic), or a direct `POST /api/v1/intent/route` call (typed text, no microphone/`voice` extras needed) — plus `GET /api/v1/intent/status` for introspection. Routing is deliberately rule/keyword-based (substring matching via `normalize_text`/`phrase_matcher`), not an on-device LLM, chosen for zero resource cost on Pi-class hardware over the 1-4GB+ RAM an LLM would need — documented as a revisitable trade-off once Phase 4/5 register enough real intents to need heavier NLU. Every routed outcome (matched or not) publishes an `IntentRoutedEvent` on a new `intent_events` bus that nothing subscribes to yet; `014_Conversation_UI`'s frontend still echoes transcripts via TTS rather than a real routed reply — wiring that up was explicitly left out of `015`'s scope. **`016_Session_Memory` gives that router short-term conversational context**: `backend/app/services/session_memory_service.py`'s `SessionMemoryService` records recent turns and the last-matched intent per session (bounded by `SESSION_MEMORY_MAX_TURNS`, evicted after `SESSION_MEMORY_TTL_SECONDS` of inactivity — both env-only deployment knobs, not DB-overridable), and `IntentRouterService.route()` now optionally records into one after every call. Deliberately **in-memory and per-process, not DB-backed** — `016`'s own feature doc's "Persistence decision" section reasons through why durable, cross-session memory is a separate future feature (`033_Context_Memory`, not started) rather than a reason to pull Phase 4's first-new-DB-model milestone forward; a backend restart clearing conversational context is expected, documented behavior, not a gap. The event-bus (voice) input path is unchanged and always uses the same default session; `POST /api/v1/intent/route` gained an optional `session_id` field so a caller (e.g. a future typed-command UI, or a test harness) can thread multiple independent conversations through the same endpoint. **`033_Context_Memory` closes Phase 3 alongside `034_Search` (still not started) with the durable counterpart `016` deferred**: a new `context_facts` table (`backend/app/repositories/context_memory_repository.py`/`services/context_memory_service.py`, `ContextMemoryService`'s `remember`/`recall`/`recall_all`/`forget`/`forget_all`) stores user preferences learned over time and recurring patterns, retrievable by the intent router and other features via `GET`/`PUT`/`DELETE /api/v1/context[/{key}]`. **This is the second real DB model/migration (`backend/alembic/versions/0002_create_context_facts_table.py`), and — correcting Phase 4's own entry — it landed here, in Phase 3, not Phase 4**: durable "preferences learned over time" is, by definition, data that must survive a restart, unlike `016`'s deliberately in-memory store; see `033`'s own "Precondition check" and `BACKLOG.md`'s "Resolved ahead of schedule" (mirroring `008_Settings`' original ahead-of-schedule call). Applies data-minimization guidance from `docs/architecture/06_SECURITY.md`: bounded value sizes (`value` ≤1000 chars, `source` ≤64 chars), no automatic bulk-copying from `016`'s conversation history, and a `DELETE /api/v1/context`/`DELETE /api/v1/context/{key}` "forget everything/forget one fact" capability so nothing retained is uninspectable or unrevocable. No `main.py`/`app.state` change was needed — `ContextMemoryService` is constructed fresh per-request via `Depends`, exactly like `SettingsService`, unlike `016`'s in-process `SessionMemoryService` singleton. **`007_Dashboard` is done too**: the home route (`/`) is a real widget-hosting screen (greeting, clock, the existing health check, placeholder tiles for unbuilt features) — see `frontend-dashboard/src/components/dashboard/` and `frontend-dashboard/src/routes/DashboardPage.tsx`. **`008_Settings` is done as well**: `app_name`/`default_theme` are now DB-backed and writable at runtime (`GET`/`PATCH /api/v1/settings`, a Settings page in the dashboard) — this is the app's first real persistence, `backend/app/db/models.py`'s `SettingModel` plus `backend/alembic/`, introduced ahead of the originally-planned Phase 4 (see `BACKLOG.md`). **`009_Assistant_Onboarding` closes out Phase 0**: a first-run wizard (`frontend-dashboard/src/routes/OnboardingPage.tsx`, route `/onboarding`) walks a new user through naming the assistant and picking a theme, gated by a third Settings key (`onboarding_complete`) that `AppShell` checks on every route — skippable, and re-runnable via a link on the Settings page, not a one-time gate. `backend/app/domain`, `backend/app/services`, and `backend/app/repositories` each now hold one settings module (covering eleven keys, including `011`'s `wake_word_enabled`/`wake_word_model`/`wake_word_sensitivity`, `012`'s `stt_enabled`/`stt_model`/`default_language`, and `013`'s `tts_enabled`/`tts_voice`) plus `015`'s new `domain/intent.py`/`services/{intent_router_service,builtin_intents}.py` (no repository — routing is stateless, nothing to persist), `016`'s `domain/session_memory.py`/`services/session_memory_service.py` (also no repository — in-memory by design, see `016`'s Persistence decision), and `033`'s `domain/context_memory.py`/`services/context_memory_service.py`/`repositories/context_memory_repository.py` (the second real repository, backed by the second real DB table — see `db/models.py`'s `ContextFactModel`). No other feature work (reminders, media integrations, etc.) has started, and `frontend-mobile/`, `shared/`, `plugins/` (still no real plugin in it) remain placeholder directories only. Everything else under `docs/` remains the design specification driving that future work.

## Commands

```bash
make setup         # bootstrap backend venv + install all dependencies (or scripts/setup.sh, scripts/setup.ps1)
make backend-dev   # run FastAPI backend with reload, http://localhost:8000
make frontend-dev  # run Vite dev server, http://localhost:5173
make lint          # Ruff + mypy (backend), ESLint + tsc (frontend)
make format        # Black (backend), Prettier (frontend)
make test          # Pytest (backend), Vitest (frontend)
make docker-up     # docker compose up --build
make docker-down   # docker compose down
```

Without `make` (native Windows without Git Bash/WSL), run the underlying commands directly from `backend/README.md` and `frontend-dashboard/README.md`. Full setup walkthrough: `docs/guides/Setup_Guide.md`. Day-to-day conventions (where new code goes, testing patterns): `docs/guides/Developer_Guide.md`.

Both backend and frontend test suites are split into `unit/` and `integration/` (see `docs/architecture/08_TESTING_STRATEGY.md`). End-to-end tests (Playwright, spans both services) live in `tests/` — see `tests/README.md`; not wired into CI. A single test: `pytest tests/unit/test_config.py::test_defaults_are_safe_for_an_unconfigured_deployment` (backend, from `backend/`) or `npx playwright test e2e/smoke.spec.ts -g "dashboard loads"` (E2E, from `tests/`).

## What Digital Chintu is

Digital Chintu is a planned **open-source, self-hosted AI home assistant platform** (see [docs/Foundation/01_Project_Vision.md](docs/Foundation/01_Project_Vision.md)):
- Multi-client: Smart Display, Web dashboard, Android (iOS later)
- Backend-first design
- Assistant name is configurable at onboarding (not hardcoded)
- No paid subscriptions required for core functionality
- Plugin architecture for extensibility (e.g. Home Assistant integration)
- Offline-first where practical
- Must run on Raspberry Pi, Linux, Windows, and Docker

## Architecture

From [docs/Foundation/02_System_Architecture.md](docs/Foundation/02_System_Architecture.md); scaffolded so far vs. still planned:
- Core Backend: FastAPI, Clean Architecture with Service Layer + Repository Layer — **implemented for one feature** (`backend/app/{api,core,domain,services,repositories,db}`; `008_Settings` populated one module per layer, the rest are still empty pending feature work)
- Database: SQLite via SQLAlchemy, migrated with Alembic — **implemented**: `settings` table (`backend/app/db/models.py`, `backend/alembic/`), the first real model — see `docs/architecture/03_DATABASE_DESIGN.md`
- React Dashboard (web client) — **implemented** (`frontend-dashboard/`), including a Dashboard, a Settings page, and a first-run Onboarding wizard
- REST API — **implemented**: `/api/v1/health`, `/config`, `/plugins`, `/settings`; WebSocket API — planned, not yet added
- Plugin Engine — **scaffolded** (`backend/app/core/plugins.py`: discovery, `Plugin` contract, dynamic router registration — see `docs/architecture/05_PLUGIN_SDK.md`); Home Assistant/custom plugin implementations themselves are still planned, `plugins/` has none yet
- Android client, future iOS client — planned, `frontend-mobile/` is a placeholder (framework not yet chosen)
- Voice pipeline: OpenWakeWord (wake word) → Whisper.cpp (STT) → Piper (TTS) — planned, not started

## Tech stack

(From [docs/Foundation/04_Tech_Stack.md](docs/Foundation/04_Tech_Stack.md); ✅ = in use today)

| Area | Choices |
|---|---|
| Backend | ✅ Python 3.12, FastAPI, SQLAlchemy, SQLite, Alembic, APScheduler (wired into app lifespan, no jobs yet) |
| Frontend | ✅ React 19, TypeScript, Vite, Tailwind CSS v4, Framer Motion |
| Voice | OpenWakeWord, Whisper.cpp, Piper — not started |
| Testing | ✅ Pytest (backend, unit+integration), Vitest (frontend, unit+integration), Playwright (E2E, `tests/`) |
| Python lint/format | ✅ Ruff, Black, mypy (strict), type hints required |
| TypeScript lint/format | ✅ ESLint (flat config), Prettier, strict mode |

## Repository layout

(From [docs/Foundation/03_Repository_Structure.md](docs/Foundation/03_Repository_Structure.md)) — monorepo, now scaffolded:

```
backend/            FastAPI backend (Clean Architecture skeleton, see backend/README.md)
frontend-dashboard/ React + TypeScript + Vite + Tailwind dashboard (see frontend-dashboard/README.md)
frontend-mobile/    Placeholder — Android/iOS framework not yet chosen (frontend-mobile/README.md)
shared/             Placeholder — shared client code, populated once an API surface exists
plugins/            Plugin engine implemented (backend/app/core/plugins.py); no real plugin dropped in yet
docs/               Specifications (this folder)
docker/             Docker documentation (Dockerfiles live per-service; docker-compose.yml at repo root)
scripts/            Cross-platform dev bootstrap scripts (setup.sh, setup.ps1)
tests/              Cross-cutting Playwright E2E suite
```

## Documentation structure — how to navigate `docs/`

The docs are organized in layers with different levels of detail; when implementing, read the most specific relevant doc first, but check the Foundation pack for repo-wide conventions:

- **`docs/Foundation/`** — the initial foundation pack (numbered 00–10). This is the most concrete/authoritative source for architecture, tech stack, repo layout, and coding standards *before any feature work begins*. Per [10_Master_Claude_Prompt.md](docs/Foundation/10_Master_Claude_Prompt.md), foundation work should be completed (backend/frontend skeleton, Docker, CI/CD) before any feature implementation starts.
- **`docs/SDS/`** — the Software Design Specification, organized by domain area (`00_Platform`, `01_UI`, `02_Backend`, `03_Voice`, `04_Productivity`, `05_Media`, `06_AI`, `07_Clients`, `08_Plugins`, `09_Operations`). Each doc is currently a template stub following a fixed 15-section outline (Context, User Stories, Functional/Non-functional Requirements, UX Flow, UI Components, Backend Design, Database, APIs, WebSocket Events, Configuration, Test Plan, Manual QA, Claude Code Prompt, Definition of Done) — sections are largely unfilled placeholders (`(TODO)`) and need to be fleshed out with real requirements before/while a given feature is implemented.
- **`docs/features/`** — numbered, sequential feature specs (001 through 050) intended to be implemented roughly in order, each building on the previous ones without breaking them. Recurring constraints: must run on Raspberry Pi/Linux/Windows/Docker, support dark and light themes, require no paid services, and be independently testable. `001_Project_Setup.md` is filled in and done; `002`–`009` have a Status note reconciling them against what 001 already delivered — all of `004`–`009` are done (`004` has two narrow, tracked-in-BACKLOG.md gaps); `010_Plugin_Framework` is done and implemented (see BACKLOG.md); `011` onward are still untouched template stubs.
- **`docs/architecture/`** — filled in for what's actually implemented: `01_SYSTEM_ARCHITECTURE`, `02_REPOSITORY_STRUCTURE`, `03_DATABASE_DESIGN`, `04_API_GUIDELINES`, `05_PLUGIN_SDK`, `06_SECURITY`, `07_DEPLOYMENT`, `08_TESTING_STRATEGY`, `09_UI_DESIGN_SYSTEM` all describe real, current behavior (each also lists what's still a gap).
- **`docs/guides/`** — `Setup_Guide.md`, `Developer_Guide.md`, `Coding_Standards.md`, and `Git_Workflow.md` are filled in and real. `Prompt_Usage.md` and `Release_Process.md` are still stubs — nothing has been decided for those yet; don't invent a policy in them.

## Recurring constraints across specs

These show up repeatedly across the spec docs and should hold for any implementation work in this repo:
- Cross-platform: Raspberry Pi, Linux, Windows, and Docker
- No paid subscriptions/services required for core features
- Dark mode and light mode support in UI, with a glassmorphism-influenced design language; responsive and accessible
- Assistant name must remain a runtime-configurable setting, never hardcoded
- Each feature should be independently testable and must not break previously implemented features
- Conventional commits are expected for any generated commit
