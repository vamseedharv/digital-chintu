# 060 Intent Router

Status: **implemented** — see [docs/features/015_Intent_Router.md](../../features/015_Intent_Router.md)
for the full design rationale (input paths, the rule-based-vs-LLM
trade-off and recommendation, event-bus shape). This document is the
domain-area reference; the feature doc is the authoritative "why."

## Purpose

Map a user utterance (spoken, transcribed by `012_Speech_To_Text`, or
typed directly) to a registered handler that produces a response — the
first stage of Phase 3 (AI & Context), and the extension point every
later feature that needs "the assistant does something when you say X"
(Phase 4 productivity, Phase 5 media, Phase 8 plugins) registers against,
without modifying this router itself.

## Context

Builds directly on Phase 2's voice pipeline: `011_Wake_Word` ->
`012_Speech_To_Text` already produce a `TranscriptionEvent` for every
recognized utterance, published on `app/core/voice/stt_events.py`'s
`transcription_events` bus. This feature is the first real subscriber to
that bus (previously anticipated but unbuilt — see `012`'s and `014`'s own
docs). `013_Text_To_Speech`'s `synthesize()` is available for anything
that wants to speak a routed response aloud, but this feature does not
call it itself (see Non-functional Requirements).

## User Stories

- As a user, I say "what time is it" and get the current time back.
- As a user, I ask "who are you" and get the assistant's current name —
  reflecting a rename made through Settings immediately, not after a
  restart.
- As a developer adding a Phase 4/5 feature, I register a new intent by
  calling `IntentRouterService.register(IntentHandler(...))` once, at
  startup — I never edit `app/services/intent_router_service.py` or
  `app/core/intent/*` itself.
- As a developer/tester, I can exercise the router with `POST /api/v1/
  intent/route {"text": "..."}` without a microphone, without the `voice`
  extras installed, and without waking the real wake-word/STT pipeline.

## Functional Requirements

1. Accept an utterance from either of two paths (see `015`'s own doc for
   the full statement): the `transcription_events` bus (automatic,
   real/simulated speech), or `POST /api/v1/intent/route` (typed text).
2. Match the utterance against every registered `IntentHandler`, in
   registration order; the first whose `matcher(text)` returns `True`
   handles it. No match -> a generic, non-error fallback response.
3. Ship with three built-in handlers (`greeting`, `what_time_is_it`,
   `who_are_you`) solely to prove the router end-to-end — not a
   product-complete intent set (Phase 4/5 features supply those).
4. Publish every routed outcome (matched or not) as an `IntentRoutedEvent`
   on a new `intent_events` bus, correlated to the `TranscriptionEvent`
   that triggered it when the event-bus path was used.
5. Expose `GET /api/v1/intent/status` for introspection (which handlers
   are currently registered) — useful for manual QA and for a future
   feature to confirm its own registration succeeded.

## Non-functional Requirements

- Cross platform — no OS-specific behavior; matching is pure Python.
- No paid subscriptions — no cloud NLU/LLM API; see `015`'s "Routing
  approach" for the full on-device-LLM-vs-rule-based trade-off analysis
  and recommendation.
- Offline-first where practical — trivially true here: rule-based
  matching needs no network, no model download, no external service ever.
- A matcher or handler raising must never crash the caller (HTTP request
  or event-bus dispatch) — always fails soft to a safe fallback.

## UI

Not applicable — this feature is backend-only (see `015`'s Non-goals for
why a typed-command UI wasn't added here, even though the REST endpoint
that would back one already exists).

## Backend

- FastAPI: `app/api/v1/endpoints/intent.py` (two endpoints, see APIs).
- Clean Architecture: `app/domain/intent.py` (pure contracts/utilities) ->
  `app/services/{intent_router_service,builtin_intents}.py` (application
  logic, no I/O of its own beyond what a registered handler's `handle`
  closure chooses to do).
- Service Layer: `IntentRouterService` — registration + routing.
- Repository Layer: none — routing is stateless, nothing to persist (see
  Database).
- Infra bridge: `app/core/intent/{events,runtime}.py` — the event-bus
  subscription lifecycle, structured identically to `app/core/voice/
  stt_events.py`/`stt_runtime.py`, deliberately outside `core/voice/`
  itself since this router's input isn't audio-specific.

## Database

None. Routing is stateless; no schema, no migration, no indexes.

## APIs

| Method | Path | Body | Response |
|---|---|---|---|
| `POST` | `/api/v1/intent/route` | `{"text": str}` (1-500 chars) | `{"recognized": bool, "intent": str \| None, "response": str}` |
| `GET` | `/api/v1/intent/status` | — | `{"registered_intents": list[str]}` |

## WebSocket Events

No client-facing WebSocket. `intent_events` (`app/core/intent/events.py`)
is an in-process pub/sub bus, the same kind `wake_word_events`/
`transcription_events` already are — nothing subscribes to it yet; a
future feature (e.g. a revised `014_Conversation_UI` that speaks/displays
real routed replies instead of echoing the transcript) would.

## Configuration

None. No new environment variables, no new `008_Settings` keys — this
feature reads the existing `app_name` setting (via a fresh resolution per
call, not a cached value) but doesn't introduce any setting of its own.

## Testing

- **Unit**: `tests/unit/test_intent_domain.py`, `test_intent_router_service.py`,
  `test_builtin_intents.py`, `test_intent_runtime.py`.
- **Integration**: `tests/integration/test_intent_api.py` — both input
  paths, validation, OpenAPI coverage, a real `app_name` rename reflected
  immediately.
- **E2E**: not applicable (no frontend).

## Manual QA

See `docs/features/015_Intent_Router.md`'s own Manual QA checklist — the
same five steps, not duplicated here.

## Claude Code Prompt

Implement this feature end-to-end without breaking previous features.
Update tests, documentation, changelog, and provide a conventional commit
message. *(Fulfilled — see `docs/features/015_Intent_Router.md`, Status: Done.)*

## Definition of Done

Production-ready: implemented, tested (100% coverage on every new
module), documented, and wired into the app's real startup/shutdown
lifecycle — see `docs/features/015_Intent_Router.md`'s own Definition of
Done for the complete file list and verification results.
