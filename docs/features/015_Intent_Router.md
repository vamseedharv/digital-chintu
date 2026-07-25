# 015 Intent Router

## Status: Done

An intent classification/routing layer that maps user utterances to
registered handlers. Starts Phase 3 (AI & Context). Consumes `012_Speech_
To_Text`'s output directly (no changes to `011`/`012`'s own modules — same
precondition `012` itself set relative to `011`) and also accepts typed
text directly over HTTP — see "Input paths" below, a precondition this
feature's own brief asked to be stated explicitly.

## Objective

Give the assistant a way to turn a recognized utterance into a response,
via a small, explicit registration contract Phase 4/5 features (reminders,
media control, etc.) can add real intents to later without touching this
router's core.

## Input paths (stated explicitly, per this feature's own precondition)

This router accepts utterances from **two** independent paths:

1. **`transcription_events` (automatic)** — `IntentRouterRuntime`
   subscribes to the same bus `012_Speech_To_Text` already publishes
   `TranscriptionEvent`s on (itself fed by both real audio-driven wake
   detection and the push-to-talk fallback, `011_Wake_Word`). This is the
   "real" path once a device has a working microphone.
2. **`POST /api/v1/intent/route` (text, manual/fallback)** — accepts
   `{"text": "..."}` directly, no speech pipeline involved at all. This is
   what lets the router be exercised without any audio hardware or the
   `voice` extras (every integration test in this feature uses it), and is
   available today for a typed-command UI to call directly — **not**
   built here (see Non-goals: this feature is backend-only, no React UI
   was requested or added).

Both paths converge on the exact same `IntentRouterService.route()` call —
neither is a special case of the other.

## Routing approach: rule/keyword-based, not an on-device LLM

**Decision: rule/keyword-based matching for this pass.** Stated explicitly
per this feature's own constraint, not picked silently:

- **What was considered**: an on-device LLM (e.g. `llama.cpp` + a small
  quantized model) would generalize across phrasings an exact/substring
  match can't ("what's the deal with the time" vs. "what time is it").
  But even a genuinely small quantized model (1-4GB+ RAM for anything with
  usable quality) is a new, heavy dependency that doesn't fit this
  project's existing Pi-resource discipline — `012`'s own STT default
  (`tiny.en`, ~273MB) was chosen specifically to fit inside
  `docker-compose.yml`'s 512m backend `mem_limit` *alongside* the rest of
  the app; an LLM at 1-4GB+ wouldn't fit at all without a much larger
  memory budget, on hardware (Raspberry Pi) this project treats as a first-
  class target, not an afterthought. It would also need its own model-
  download/caching story (mirroring `011`-`013`'s "opt-in extra, offline
  after first download" pattern) for a capability whose actual required
  breadth is still unknown — Phase 4/5's real intents don't exist yet.
- **What was chosen**: plain substring matching against a normalized
  (lowercased, punctuation-stripped, whitespace-collapsed) utterance
  (`app/domain/intent.py`'s `normalize_text`/`phrase_matcher`). Zero
  resource cost, zero new dependencies, fully deterministic, and trivially
  unit-testable without any ML runtime.
- **Trade-off being accepted**: no paraphrase generalization — only
  utterances containing a registered phrase are recognized. Given "a
  small built-in intent set for end-to-end proof" was the actual ask here
  (not broad NLU), this is the right trade for *this* pass.
- **Recommendation**: revisit an on-device LLM (or a lightweight
  intent-classification model, a middle ground between the two) once
  Phase 4/5 features register enough real intents to reveal whether
  rule-based matching's limits actually matter in practice — not
  speculatively now. The registration interface (`IntentHandler`,
  `IntentRouterService.register()`) doesn't need to change either way:
  a future LLM-backed matcher is just a different `matcher`/`handle`
  implementation behind the same contract.

## User Stories

- As a user, saying (or typing) "what time is it" gets a spoken/displayed
  answer with the current time.
- As a user, asking "who are you" gets the assistant's current name (a
  DB-overridable Setting, `008_Settings`) — resolved fresh each time, so
  renaming the assistant is reflected immediately, not just after a
  restart.
- As a developer building a Phase 4/5 feature, I register a new intent
  via `IntentRouterService.register(IntentHandler(name=..., matcher=...,
  handle=...))` — no changes to this router's own files needed.
- As a developer testing without a microphone or the `voice` extras
  installed, I call `POST /api/v1/intent/route` directly.

## Functional Requirements

1. `app/domain/intent.py` — `IntentHandler` (name, matcher, handle),
   `IntentRouteResult` (recognized, intent_name, response_text,
   source_text), `normalize_text()`, `phrase_matcher()`. Pure,
   framework-independent, no I/O.
2. `app/services/intent_router_service.py` — `IntentRouterService`:
   `register()` is the entire extension contract; `route()` tries
   registered handlers in registration order, first match wins, falls
   back to a generic "I didn't understand that." response when nothing
   matches. A raising matcher is treated as "no match" (skipped, logged);
   a raising handler returns a generic error response — both fail-soft,
   matching the same standard `WakeWordEventBus`/`TranscriptionEventBus`
   already hold themselves to (one bad listener/handler never takes down
   anything else).
3. `app/services/builtin_intents.py` — `register_builtin_intents()`
   registers exactly three: `greeting` ("hello"/"hi there" -> a canned
   greeting), `what_time_is_it` (-> current server time, formatted
   12-hour), `who_are_you` (-> `"I'm {app_name}, your assistant."`,
   `app_name` resolved fresh per call — see Backend Design).
4. `app/core/intent/events.py` / `runtime.py` — `IntentRoutedEvent` +
   `IntentEventBus` (identical shape to `012`'s own `TranscriptionEvent`/
   `TranscriptionEventBus`), `IntentRouterRuntime` (subscribes to
   `transcription_events`, routes via the service, publishes
   `IntentRoutedEvent` on `intent_events`). No `enabled` toggle — routing
   has no resource cost to gate, unlike the ML-backed voice runtimes.
5. `POST /api/v1/intent/route`, `GET /api/v1/intent/status` (see Input
   paths and APIs below).

## Non-goals

No on-device LLM in this pass (see "Routing approach" above — a
deliberate, documented deferral, not an oversight). No wiring into
`014_Conversation_UI`'s frontend to replace its transcript-echo-via-TTS
behavior with a real routed reply — `014`'s own doc anticipated this
feature would eventually make that possible, but doing so wasn't part of
this feature's actual deliverables (intent router service, built-ins,
registration API, tests) and touching a previously-shipped feature's UI
behavior beyond what was asked is exactly the kind of scope creep "do not
implement future features" rules out; a future feature can subscribe to
`intent_events` and update the Conversation UI accordingly. No React
UI/typed-command box (this feature is backend-only, per its own brief —
`POST /api/v1/intent/route` is the callable surface such a box would use
later). No Settings integration — no new configurable knobs exist for
this feature (no enable/disable toggle — see Functional Requirement #4).
No database/persistence — routing is stateless; a transcript/response
history is `016_Session_Memory`'s concern, not started. No multi-language
intent responses — built-in response text is English-only for this proof
of concept, same explicitly-deferred non-goal every prior voice feature
in this repo has kept bounded (see `032_Multilingual`'s own Non-goals for
the frontend-i18n side of this same discipline).

## Non-functional Requirements

- Cross-platform: no OS-specific behavior; works on Raspberry Pi, Linux,
  Windows, and Docker — trivially, since rule-based matching has
  effectively zero resource cost (see "Routing approach").
- No paid services required — no cloud/LLM API of any kind.
- Independently testable without real audio hardware or the `voice`
  extras: `POST /api/v1/intent/route` needs neither; the event-bus path is
  tested by publishing directly to `transcription_events`, the same
  approach `test_wake_word_api.py`/`test_conversation_api.py` already use.
- Fails safely: a matcher or handler raising never crashes the process —
  see Functional Requirement #2.

## Backend Design

- `app/domain/intent.py`: pure contracts + utilities, no dependencies on
  the rest of the app.
- `app/services/intent_router_service.py`: the actual matching/
  registration logic — importable by `api/` per this repo's `api ->
  services -> repositories -> domain` layering (`import-linter`, no new
  contract needed).
- `app/services/builtin_intents.py`: assembles the three built-in
  `IntentHandler`s. `who_are_you` needs the *current* `app_name`, a
  DB-overridable Setting — its `handle` closure takes a `get_app_name:
  Callable[[], str]` dependency (constructor-injected, not imported), kept
  intentionally simple as a plain callable rather than a full settings-
  service dependency, since that's all this one handler needs.
- `app/main.py`'s `_make_app_name_resolver(app)` builds that callable: on
  each call, it resolves `app.dependency_overrides.get(get_db, get_db)`
  — the *currently installed* DB dependency, not a snapshot taken at
  startup — so it respects `tests/conftest.py`'s test-database override
  the exact same way `lifespan()`'s own settings resolution already does.
  This means "who are you" always reflects the live `app_name`, including
  after a `PATCH /api/v1/settings` rename, with no restart needed —
  verified in both the unit tests (a fake `get_app_name` returning
  different values on successive calls) and the integration tests (a real
  `PATCH` followed by a real route call).
- `app/core/intent/events.py` / `runtime.py`: the event-bus bridging
  piece, structured identically to `app/core/voice/stt_events.py`/
  `stt_runtime.py` — a new pipeline *stage* (STT -> intent), not part of
  the audio-specific `core/voice/` package, since this router's input
  isn't audio-specific (see Input paths).
- `app/main.py` wiring: `create_app()` constructs `IntentRouterService()`
  and registers the built-ins (no DB access — registration only stores
  callables, exactly like the voice runtimes' own constructors), then
  constructs `IntentRouterRuntime(service=...)`. `lifespan()` starts it
  after `conversation_runtime` and stops it first alongside
  `conversation_runtime` (same "nothing depends on this, stop it first"
  reasoning `013`/`014` already documented for their own runtimes — both
  `conversation_runtime` and `intent_router_runtime` are pure consumers of
  the wake-word/STT buses).

## Database

None. Routing is stateless — no new model, no migration (see Non-goals).

## APIs

- `POST /api/v1/intent/route` — body `{"text": str}` (non-blank, ≤500
  chars), returns `{"recognized": bool, "intent": str | None, "response":
  str}`. `422` for blank/over-length text.
- `GET /api/v1/intent/status` — `{"registered_intents": list[str]}`, the
  currently-registered handler names in registration order.

## WebSocket Events

None new over HTTP/WS transport — `intent_events` (see Backend Design) is
an **in-process** event bus, the same kind `wake_word_events`/
`transcription_events` already are, not a client-facing WebSocket. No
client subscribes to it yet (see Non-goals re: `014`'s UI).

## Configuration

None new. No env vars, no Settings keys — routing has no runtime knobs in
this pass (see Non-goals).

## Test Plan

- **Unit**: `test_intent_domain.py` (`normalize_text`/`phrase_matcher`),
  `test_intent_router_service.py` (registration order, first-match-wins,
  fallback, matcher/handler exception fail-soft, blank input),
  `test_builtin_intents.py` (each of the three built-ins' phrases and
  responses, `who_are_you` resolving `app_name` fresh per call),
  `test_intent_runtime.py` (fake transcription/intent buses — start/stop
  idempotency, correct `IntentRoutedEvent` correlation to its originating
  `TranscriptionEvent`, an unrecognized utterance still publishing a
  fallback event).
- **Integration** (`test_intent_api.py`): the REST path (status, route,
  validation, `who_are_you` reflecting a real `PATCH /api/v1/settings`
  rename), OpenAPI schema coverage, and — proving the *other* input path
  — publishing a `TranscriptionEvent` directly to the real, process-wide
  `transcription_events` bus through a real `create_app()`/`lifespan()`
  app and asserting a real `IntentRoutedEvent` comes out the other side.
- **E2E**: not needed — no frontend consumes this yet.

## Manual QA

1. `GET /api/v1/intent/status` — confirm `["greeting", "what_time_is_it",
   "who_are_you"]`.
2. `POST /api/v1/intent/route {"text": "what time is it"}` — confirm a
   current, correctly-formatted time.
3. `PATCH /api/v1/settings {"app_name": "Jarvis"}`, then
   `POST /api/v1/intent/route {"text": "who are you"}` — confirm the
   response says "Jarvis", not the previous name, without restarting.
4. `POST /api/v1/intent/route {"text": "turn on the lights"}` — confirm a
   graceful "I didn't understand that." (not an error).
5. With the `voice` extras installed and a real microphone: say "hello",
   confirm (via logs, or a temporary subscriber) that a real
   `TranscriptionEvent` produces a matching `IntentRoutedEvent`.

## Acceptance Criteria

- Works on Raspberry Pi, Linux, Windows, and Docker.
- No paid services required.
- Feature is independently testable without real audio hardware or the
  `voice` extras.
- Dark/light themes: not applicable — no UI in this pass.

## Definition of Done

- `backend/app/domain/intent.py`, `app/services/{intent_router_service,
  builtin_intents}.py`, `app/core/intent/{events,runtime}.py`,
  `app/api/v1/endpoints/intent.py` (registered in `router.py`),
  `app/main.py` wiring.
- Backend tests: `test_intent_domain.py`, `test_intent_router_service.py`,
  `test_builtin_intents.py`, `test_intent_runtime.py`,
  `test_intent_api.py` — 100% coverage on every new module; full suite at
  284 passed (the same 9 pre-existing environment-dependent failures
  already documented since `031`/`032` — this dev venv has the `voice`
  extras genuinely installed, which those specific tests' own docstrings
  require to be *absent* to exercise their real fail-soft path — not a
  regression introduced here).
- `make lint && make test` green (backend; no frontend changes in this
  feature).
- `docs/SDS/06_AI/060_Intent_Router.md` fleshed out.
- `ROADMAP.md`'s Phase 3 updated (this feature started/closes `015`;
  `016_Session_Memory`/`033_Context_Memory`/`034_Search` remain not
  started).

## Sources

- This repo's own `011`-`014`/`031`/`032` precedent — the primary source:
  every architectural choice here (event-bus shape, fail-soft handling,
  "resolve fresh, don't cache at registration" for Settings-backed values,
  opt-in-extra reasoning) mirrors an already-established, already-reviewed
  pattern rather than inventing a new one.

## Git

Branch `feature/015-intent-router` (on top of `feature/032-multilingual`).
Conventional commits. CHANGELOG updated.
