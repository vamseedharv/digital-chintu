# Backlog

Granular, short-horizon items — smaller than a `docs/features/` entry, or
groundwork a future feature will need. For strategic/phase-level sequencing,
see [ROADMAP.md](ROADMAP.md). Roughly ordered by priority within each
section; not dated commitments.

## Before Phase 1 (Plugin Framework) starts

- [x] Design the plugin extension point: a discovery mechanism, a plugin
  interface/base class, and a dynamic router-registration hook in
  `backend/app/main.py`'s `create_app()`. Done and implemented — see
  `docs/features/010_Plugin_Framework.md` (Status: Done) and
  `docs/architecture/05_PLUGIN_SDK.md`. `plugins/home-assistant/`
  (`041_Home_Assistant`/`042_Device_Control`, both Status: Done) is the
  first real plugin using it — building it fixed two genuine gaps in the
  SDK itself: a multi-file-plugin import gap in the loader (041), and no
  way for a plugin to reach the intent router, closed by a new
  `Plugin.register_intents()` hook (042) — see the SDK doc's "Learnings
  from 041_Home_Assistant"/"Learnings from 042_Device_Control".
  **Phase 8 is now closed.**

## Resolved ahead of schedule

- [x] ~~Introduce the first SQLAlchemy model and Alembic at the same time —
  not before~~. **Superseded**: `008_Settings` needed real persistence to be
  a working feature (a Settings page that can't durably save anything isn't
  one), so it — not `017_Reminders` (Phase 4) — became the first real DB
  model and introduced Alembic. This was an explicit decision, not a silent
  one; see `docs/features/008_Settings.md` and
  `docs/architecture/03_DATABASE_DESIGN.md` for the full reasoning. Phase 4
  now reuses this same Alembic setup rather than introducing it fresh.
- [x] ~~The second new model lands in Phase 4, on top of `008`'s Alembic
  setup~~. **Superseded again, same direction**: `033_Context_Memory`
  (Phase 3) needed the second real table (`context_facts`) — durable,
  cross-session "user preferences learned over time and recurring
  patterns" is, by definition, data that must survive a restart, unlike
  `016_Session_Memory`'s deliberately in-memory short-term store (see
  `016`'s own "Persistence decision"). Flagged and decided explicitly in
  `docs/features/033_Context_Memory.md`'s "Precondition check", not
  assumed; see `docs/architecture/03_DATABASE_DESIGN.md` for the schema.
  Phase 4 (`017_Reminders` etc.) now reuses both the Alembic setup *and*
  the "second table" pattern already proven out, rather than either being
  novel when that phase starts.

## Before Phase 4 (Productivity) starts

- [x] ~~Register the first APScheduler job and confirm the scheduler
  survives process restarts / app reloads as expected~~. **Done**:
  `017_Reminders` (Phase 4's own first feature) registers
  `ReminderRuntime`'s recurring due-check sweep as the scheduler's first
  real job, and verifies against a real process restart — not just a
  test — that both the re-registered job and each reminder's fired/unfired
  state survive; see `docs/features/017_Reminders.md`'s own Manual QA and
  "Why a recurring sweep, not per-reminder jobs" sections. Note:
  `016_Session_Memory`'s `SessionMemoryService` deliberately does *not*
  use the scheduler for its own eviction (expired sessions are purged
  lazily, on next access) — that remains a separate, still-open
  possibility for a future scheduler job, not something this item forced.

## Optional follow-up to 034 (Search)

- [ ] Consider adding a self-hosted SearXNG service to the root
  `docker-compose.yml`, so a fresh `docker compose up` gets working web
  search out of the box (`SEARCH_PROVIDER_URL` pointed at the new
  service) instead of requiring an operator to run one separately and
  set the env var themselves. Not done in `034_Search` itself — a new
  always-on Docker service (image size, resource footprint on
  Raspberry-Pi-class hardware, its own update/security-patch cadence) is
  a bigger infra decision than that feature's own scope, and
  `SEARCH_PROVIDER_URL` already works today against any existing SearXNG
  instance (self-hosted elsewhere, or a trusted public one) without this.

## Optional follow-up to 052 (Cloud Voice Endpoints)

- [ ] Real per-session private-audio-delivery routing. `052e`/`052f`
  wired up genuine capability negotiation and authenticated private-mode
  grants (`session_config.mode` can now say `"private"` for real), but
  every session's actual wake-word/transcript traffic still flows
  through the pre-existing global `wake_word_events`/`transcription_events`
  buses → `ConversationRuntime` broadcast, identically regardless of
  negotiated mode — a private session is negotiated as private but not
  yet *delivered* as private. Building this needs new WS message types
  (an audio-chunk-over-WebSocket transport, a transcript-receipt message
  scoped to one connection) that the epic's own reviewed Phase 1 plan
  never specified (only `capability_report`/`session_config` were
  designed in `052b`) — real design work, not a small addition. See
  `app/core/voice/session_manager.py`'s own module docstring and
  `docs/features/052_Cloud_Voice_Endpoints.md`'s "Phase 4 progress"
  section for the full reasoning.
- [ ] Native Android/iOS `VoiceEndpoint` implementations — `052f`'s
  `VoiceEndpoint` interface (`frontend-dashboard/src/voice/voiceEndpoint.ts`)
  has exactly one implementation (`BrowserVoiceEndpoint`); a native app
  would need real platform audio-capture code, explicitly out of this
  epic's own scope from Phase 1 onward.
- [ ] Real cloud `SpeechProvider`/`WakeWordProvider` adapters (Azure/
  Deepgram/OpenAI/Google) — only the Protocol boundary ships
  (`052a`); see `docs/architecture/07_DEPLOYMENT.md`'s "Cloud voice
  provider configuration" section for exactly where a future adapter
  would plug in.

## Before Phase 2 (Voice Pipeline) or another theme-affecting feature starts

- [ ] Wire `frontend-dashboard/src/theme/ThemeProvider.tsx` to actually
  consume the backend's `default_theme` setting (now writable via
  `GET`/`PATCH /api/v1/settings`, see `docs/features/008_Settings.md`).
  Today `ThemeProvider` only checks `localStorage` then OS
  `prefers-color-scheme` — changing `default_theme` persists correctly but
  has no visible effect on a fresh browser's initial theme. Predates 008;
  deliberately not fixed under that feature's banner since it's a separate,
  bounded async-bootstrap change to already-tested core theming code.

## Verification gaps (environment-blocked, not skipped)

- [ ] `tests/e2e/conversation.spec.ts`'s `firefox` project
  (`014_Conversation_UI`) couldn't be run on this Windows dev machine —
  Playwright's bundled Firefox fails to launch here with "the application
  has failed to start because its side-by-side configuration is incorrect"
  (a missing Visual C++ redistributable on this machine specifically, not a
  code/config issue — `chromium`, `webkit`, and `mobile-chrome` all launch
  and pass the same spec cleanly). Re-run `npx playwright test
  e2e/conversation.spec.ts --project=firefox` once that's installed, or from
  CI/a machine that already has it.
- [ ] Run `scripts/setup.ps1` on native Windows PowerShell (this session only
  verified its logic mirrors the tested `scripts/setup.sh`, never executed
  it directly — no native PowerShell runner was available).
- [ ] Run the native dev path and Docker Compose stack on physical Raspberry
  Pi hardware (multi-arch images are confirmed by base-image choice, not by
  running on a real device).
- [ ] Re-verify Docker `cpus` resource limit enforcement on a newer Docker
  Engine — confirmed as a no-op on Engine 20.10 / Compose 2.2.3 via
  `docker inspect` (`mem_limit` **is** enforced there; `cpus` isn't).
- [ ] `051_Browser_Wake_Word`'s client-side detection pipeline
  (`getUserMedia` → `AudioWorklet` → `onnxruntime-web` → real
  melspectrogram/embedding/classifier ONNX inference) was never run
  end-to-end in a real browser against the real downloaded model files —
  no such environment (a real Chrome/Firefox instance with microphone
  access) was available while building it. Tensor names/shapes are
  traced precisely from the real Python `openwakeword` source and covered
  by unit tests with faked ONNX sessions, but a real-browser smoke test
  (enable `browser_wake_word_enabled`, say the wake word, confirm the
  dashboard starts listening) plus empirical sensitivity tuning are the
  natural next steps before relying on this in a real deployment. See
  that feature's own "Testing"/"Manual QA" sections.
- [ ] `052_Cloud_Voice_Endpoints`' `052g` capability detection
  (`frontend-dashboard/src/voice/capabilities.ts`) was never run in a
  real browser — `wasmSimd`'s `WebAssembly.validate()` probe module is
  the canonical bytes used by the widely-referenced `wasm-feature-detect`
  package, not independently re-verified here; `audioWorklet`/
  `sharedArrayBuffer`/`mediaRecorder`/`opus` are straightforward runtime
  checks but likewise untested against a real Chrome/Firefox/Android TV
  WebView. Same root cause as the `051` gap directly above — no browser
  environment available while writing this.
- [ ] `052_Cloud_Voice_Endpoints`' `052h` Android TV compatibility pass
  was a documented code review against publicly known WebView
  constraints, not a hardware-verified pass — no real Android TV device
  or emulator was available. See `docs/features/052_Cloud_Voice_Endpoints.md`'s
  "Phase 5 progress" section for the specific findings and its own
  explicit recommendation to re-verify on real hardware before
  advertising Android TV as supported anywhere user-facing.

## Security

- [x] Add repo-wide authentication/authorization before any *other*
  endpoint exposes sensitive data or write operations. **Resolved by
  `037_User_Profiles`**: real, DB-backed household user accounts
  (`app/services/user_auth_service.py`'s `UserAuthService`, a second
  `InMemorySessionStore` instance sharing the same mechanism
  `048_Admin_Panel`'s own `AdminAuthService` already used — see that
  feature's own "Architecture decision" for exactly what's shared vs.
  kept deliberately separate from the admin credential). `048`'s own
  `ADMIN_PASSWORD`-gated `/api/v1/admin/*` surface is untouched, still
  its own separate concern (an instance-operator gate, not a household
  member account). **Still a deliberate scope boundary, not total
  coverage**: every other `/api/v1` endpoint (reminders, todos, notes,
  etc.) remains household-wide/unauthenticated, same posture as before
  — `037` added real accounts and a `/users/me`-scoped self-service
  surface, not per-user data scoping across the rest of the app (see
  that feature's own "Non-goals"). See
  `docs/architecture/06_SECURITY.md`'s "Household user authentication"
  section and `docs/features/037_User_Profiles.md`'s own "Architecture
  decision".
- [ ] Add dependency-vulnerability scanning to CI (nothing currently checks
  `pip`/`npm` dependencies for known CVEs).
- [x] Decide a secrets-management story before Phase 5 (Media & Info)
  integrations need API keys/OAuth tokens — plain `.env` won't be
  appropriate for multi-user or shared deployments. **Resolved by
  `023_Weather`**, the first Phase 5 feature (`022_Google_Calendar` was
  flagged as needing OAuth first but deliberately scoped itself to a
  read-only ICS feed URL instead, precisely to avoid resolving this item
  a phase early — see `022`'s own "Precondition check"). `023_Weather`
  genuinely needed a real OpenWeatherMap API key, so this is where it got
  solved: an encrypted `secrets` table
  (`backend/app/db/models.py`'s `SecretModel`) + Fernet symmetric
  encryption (`backend/app/core/secrets/fernet_encryptor.py`) + a single
  env-only master key (`SECRET_ENCRYPTION_KEY`, never DB-overridable —
  the database is exactly what it protects). Designed once as shared
  infrastructure (`backend/app/services/secrets_service.py`'s
  `SecretsService`) rather than solved ad hoc for Weather alone — see
  `docs/architecture/06_SECURITY.md`'s "Secrets management" section for
  the full design, including why an OS keyring (unreliable on headless
  Linux/Docker, this app's primary deployment targets) and a full
  external vault (disproportionate operational overhead for a
  single-tenant, self-hosted app) were both considered and rejected.
  `024_News`, `025_Spotify`, `026_YouTube`, `027_Photo_Frame`, and
  `028_Media_Controller` should call `SecretsService` directly for their
  own credentials rather than re-solving this.

## 004 Backend Core — remaining gaps (newly tracked, not blocking)

`ROADMAP.md`'s Phase 0 table has carried `004 Backend Core` as "⚠️ Mostly
done" since the original architecture review, but neither of these two
items was ever tracked here — fixing that now while confirming Phase 0's
status for `009_Assistant_Onboarding`'s close-out. Neither has blocked any
feature built since (007, 008, 009, or Phase 1's 010), so they're low
priority, not a prerequisite for Phase 2+.

- [ ] Standardized error-response format — endpoints today raise/return
  FastAPI's defaults rather than a consistent `{error: {code, message}}`-
  style shape.
- [x] Request-logging middleware — `core/logging.py` configures the logger
  itself, but nothing logs each request/response automatically.
  **Resolved by `043_Logging`**: `app/core/request_logging.py`'s
  `RequestLoggingMiddleware` logs one structured access-log line per
  request and ties a request id into every other log line emitted while
  handling it (`app/core/logging.py`'s new `request_id_var`/
  `_RequestIdFilter`), plus an `X-Request-ID` response header. Extends
  `core/logging.py` rather than building a second, parallel logging
  path — see `docs/features/043_Logging.md`'s own "Precondition check"
  and "Architecture decision".

## Code-level cleanups (low priority, explicitly deferred already)

- [x] Backend JSON responses are `snake_case`; both frontends hand-copy them
  verbatim into TypeScript interfaces instead of transforming to
  `camelCase`. **Revisited by `038_Mobile_API`, confirmed by
  `039_Android_App`, decision: keep `snake_case`, don't introduce a
  generated/transformed client yet** — `039` resolved `frontend-mobile/`'s
  framework question (React Native, TypeScript), the exact trigger `038`
  named, but still deliberately didn't adopt codegen in the same change
  (see that feature's own "Casing/client-generation decision, revisited").
  Every endpoint already has a real `response_model`, so FastAPI's
  `/openapi.json` is ready to be a codegen source whenever it's actually
  picked up — no backend work is blocking this; generating a client into
  the still-empty `shared/` is real, unblocked follow-up work, not
  scheduled as its own numbered feature yet. See
  `docs/features/039_Android_App.md`'s own decision section and
  `DEPENDENCY_GRAPH.md`'s updated note.
- [ ] The backend's pip distribution name (`digital-chintu-backend`) wraps a
  generically-named `app` module — fine in its own venv, would collide if a
  second Python service ever shares one. Not urgent.
- [ ] `GET /api/v1/health` still returns a bare `dict[str, str]` instead of a
  Pydantic `response_model` — deliberate for an endpoint with no real
  schema. (`GET /api/v1/config`, added with the configuration system, is the
  first endpoint to use `response_model`; not retrofitting `health` since it
  genuinely has no schema to document.) See `docs/architecture/04_API_GUIDELINES.md`.
- [ ] `shared/` has no npm workspace wiring yet (no root `package.json`, no
  `workspaces` field) — set this up when it actually gets its first real
  content, not speculatively.
- [ ] `WakeWordModel.CHINTU` (`"chintu"`, `backend/app/core/config.py`) is
  a valid enum value but not a real openWakeWord model — selecting it
  (via `.env`'s `WAKE_WORD_MODEL` or `PATCH /api/v1/settings`) fails soft
  with `ModelUnavailable`/`503` rather than actually detecting "Hey
  Chintu." Pre-existing since `031_Voice_Settings`; noticed again while
  building `051_Browser_Wake_Word` (its model-serving endpoint hits the
  identical failure). Not fixed by either feature — real custom-wake-word
  training is out of scope for both; the frontend's own
  `WAKE_WORD_OPTIONS` dropdown already avoids offering it in the UI.
- [ ] This dev machine's `backend/.venv` now has the full `voice` extra
  genuinely installed and functional (real `openwakeword`/`sounddevice`/
  `pywhispercpp`), unlike the "extras aren't installed" assumption most
  of this repo's voice-pipeline tests were written against and still
  silently rely on. Found and fixed for the specific test files
  `051_Browser_Wake_Word` already had to modify substantially
  (`test_voice_runtime.py`, `test_stt_runtime.py`, `test_stt_api.py`,
  `test_wake_word_api.py` — forced via `sys.modules` patching instead of
  relying on real absence); **not** fixed in `011`/`012`/`013`/`031`'s
  own test files, which likely share the same latent assumption and may
  fail the same way on any dev machine with the extra installed. Worth a
  dedicated pass across the whole voice-pipeline test suite.

## Documentation still open

- [ ] `docs/guides/Prompt_Usage.md` and `docs/guides/Release_Process.md` are
  still one-line stubs — fill in when there's a real process to document.
- [ ] No `CODEOWNERS` — low priority until there's more than one regular
  contributor. (`CONTRIBUTING.md` now exists at the repo root.)
- [ ] `docs/MASTER_EXECUTION_PLAN.md` has been referenced by name in prior
  requests but does not exist in this repo — confirm whether it was meant
  to be committed, or stop referencing it.
- [ ] `docs/architecture/01_SYSTEM_ARCHITECTURE.md` only got targeted fixes
  when `014_Conversation_UI`/`031_Voice_Settings`/`032_Multilingual`/
  `015_Intent_Router` landed (the overview diagram, the layering table, and
  the "Known gaps" bullets each feature directly contradicted) — it hasn't
  had a full pass confirming every section (e.g. data-flow diagrams, any
  narrative prose beyond the layering table) still matches current behavior.
  Worth a dedicated audit once Phase 3 wraps up rather than continuing to
  patch it feature-by-feature.
