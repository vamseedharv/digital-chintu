# 016 Session Memory

## Status: Done

Short-term conversational context — recent turns and the most recently
matched intent, per session — so `015_Intent_Router`'s router (and, in a
future feature, `014_Conversation_UI`'s frontend) can eventually handle
follow-up utterances without every caller re-establishing context from
scratch. Second feature of Phase 3 (AI & Context), building directly on
`015`.

## Persistence decision (stated explicitly, per this feature's own
precondition)

**Decision: in-memory, per-process store. No database model, no Alembic
migration.** `016` does *not* become the second real DB model — `008_
Settings`' `SettingModel` remains the only one — and does not pull Phase
4's "first new model on top of that Alembic setup" (see
[ROADMAP.md](../../ROADMAP.md)'s Phase 4 entry, [BACKLOG.md](../../BACKLOG.md)'s
"Resolved ahead of schedule" note) forward into Phase 3.

Reasoning:

- **What this feature actually needs**: enough context to handle a
  follow-up *within* an active back-and-forth (e.g. "what time is it" then
  "and tomorrow?" without re-stating the topic) — a short, bounded window
  of recency, not a durable record.
- **What losing it on restart means**: nothing incorrect. A backend
  restart legitimately *should* drop mid-conversation context — the same
  way a phone assistant's short-term context resets when its process is
  killed. There is no user expectation that "what did we just discuss"
  survives a server reboot.
- **What would actually need persistence**: durable, cross-session memory
  ("remember my favorite team", "what did I ask you last week") — a
  fundamentally different feature, already reserved on the roadmap as its
  own item: `033_Context_Memory` (see
  [ROADMAP.md](../../ROADMAP.md)'s Phase 3 entry). That is the correct home
  for a DB-backed design (schema, retention policy, possibly per-user
  scoping once `037_User_Profiles` exists) — not a reason to introduce it
  here silently, and not blocked by this feature choosing in-memory now
  (the two stores are independent; `033` can add persistence later without
  touching `016`'s code).
- **Conclusion**: an in-memory, TTL-evicted, per-process session store is
  the correct scope for `016`. This is a deliberate scope boundary, not a
  deferral of unfinished work — see Non-goals.

## Objective

Give `015`'s router a place to record what just happened in a
conversation (recent turns, the last recognized intent) and read it back
later, bounded by both a max-turns-per-session cap and an inactivity TTL —
without introducing any new persistence layer.

## User Stories

- As a developer building a Phase 4/5 follow-up-aware intent (e.g. "set a
  timer" then "cancel it"), I can call
  `SessionMemoryService.get_recent_turns(session_id)` /
  `get_active_intent(session_id)` to see what was just discussed, without
  the caller having to resend that context on every request.
- As a developer testing multiple independent conversations at once
  (e.g. exercising the REST fallback path with different callers), I pass
  a distinct `session_id` and each conversation's history stays isolated
  from the others.
- As an operator, a session that's gone quiet for a while (default: 5
  minutes) is forgotten automatically — memory doesn't grow unbounded from
  abandoned conversations.
- As a developer, a backend restart clears all conversational context —
  documented, expected behavior (see Persistence decision above), not a
  bug to work around.

## Functional Requirements

1. `app/domain/session_memory.py` — `ConversationTurn` (utterance,
   recognized, intent_name, response_text, occurred_at) and
   `DEFAULT_SESSION_ID`, the session the event-bus (voice) input path
   always uses (there is exactly one ambient conversation stream from the
   device's own microphone — see Backend Design).
2. `app/services/session_memory_service.py` — `SessionMemoryService`:
   - `record_turn(session_id, *, utterance, recognized, intent_name,
     response_text)` — appends a turn to that session's bounded history
     (a `deque(maxlen=max_turns)`, default 10 — oldest dropped once full).
     Updates the session's `active_intent` **only** when the turn was
     recognized; an unmatched follow-up never clears a previously active
     intent (see Backend Design).
   - `get_recent_turns(session_id) -> list[ConversationTurn]` and
     `get_active_intent(session_id) -> str | None` — both return
     empty/`None` for an unknown or expired session.
   - `clear_session(session_id)` — explicit, immediate removal.
   - TTL-based eviction (default 300s of inactivity): a session goes stale
     if no new turn is recorded for that long; purged lazily, on the next
     `record_turn`/`get_recent_turns`/`get_active_intent` call — no
     background sweep task (see Backend Design).
3. `app/services/intent_router_service.py` — `IntentRouterService`
   optionally takes a `session_memory: SessionMemoryService | None` and a
   `route(text, *, session_id=DEFAULT_SESSION_ID)` keyword. When a
   `session_memory` is supplied, every `route()` call — matched,
   unmatched, or a raising handler's fallback response — is recorded into
   it after routing completes. Without one, behavior is byte-for-byte
   identical to `015` (every one of `015`'s own tests still passes
   unmodified, none of them pass `session_memory`).
4. `POST /api/v1/intent/route` accepts an optional `session_id` field
   (default `DEFAULT_SESSION_ID`, validated non-blank/≤128 chars) so a
   caller can thread multiple independent conversations through the same
   endpoint (see APIs).
5. `app/main.py` constructs one process-wide `SessionMemoryService`
   (`app.state.session_memory_service`) and passes it into the
   `IntentRouterService` it already constructs for `015` — see Backend
   Design.

## Non-goals

No new intent that actually *uses* recorded context to interpret a
follow-up (e.g. no "and tomorrow?" handler) — this feature is the
groundwork (recording + read-back API) a future Phase 4/5 handler would
consume, not that handler itself; building one now would be exactly the
"do not implement future features" scope creep this feature's own brief
rules out. No wiring into `014_Conversation_UI`'s frontend — it still
echoes transcripts via TTS, unchanged, same deferral `015` already
documented for itself. No persistence beyond process lifetime (see
Persistence decision — that's `033_Context_Memory`). No background
scheduled sweep of expired sessions — eviction is lazy, on next access
(see Backend Design); if abandoned-session churn between calls ever
becomes large enough to matter, a scheduled sweep would be
`core/scheduler.py`'s first real job, a separate decision this feature
doesn't make. No settings-page UI or DB-overridable knobs — `max_turns`/
`ttl_seconds` are env-only deployment knobs, the same tier as `011`/`012`'s
own audio-buffer knobs, not a per-user preference (see Configuration). No
`GET` endpoint to introspect a session's stored turns — nothing outside
this process needs to read them yet; a future feature that does can add
one without changing `SessionMemoryService` itself.

## Non-functional Requirements

- Cross-platform: no OS-specific behavior; a plain in-process Python
  object with no I/O — trivially works on Raspberry Pi, Linux, Windows,
  and Docker.
- No paid services required.
- Offline-first: trivially true — no network involved at all.
- Independently testable: `SessionMemoryService` has no dependency on
  FastAPI, the event bus, or a database; its clock is injectable so TTL
  behavior is tested without a real `sleep()`.
- Bounded memory: both dimensions that could otherwise grow unbounded are
  capped — turns per session (`max_turns`) and total sessions tracked
  (indirectly, via TTL eviction reclaiming abandoned ones over time).

## Backend Design

- `app/domain/session_memory.py`: pure contracts, no dependencies on the
  rest of the app — `ConversationTurn` is frozen/immutable, `DEFAULT_
  SESSION_ID` is the single shared identifier the event-bus path always
  uses.
- `app/services/session_memory_service.py`: the actual store.
  `_SessionState` (turns deque + `last_active_at` + `active_intent`) is a
  private, mutable implementation detail, not part of the public
  contract. Eviction (`_evict_expired`) runs at the start of every public
  method — O(number of tracked sessions), acceptable given this is a
  single-assistant device with realistically few concurrent
  conversations, not a multi-tenant server.
- `app/services/intent_router_service.py`: `route()` now delegates its
  existing matching logic to a renamed private `_match()`, then — if a
  `session_memory` was supplied — calls `record_turn()` with the result
  before returning it. This keeps `015`'s well-tested matching logic
  completely untouched; only the new recording step is new behavior, and
  only when a `SessionMemoryService` is actually wired in.
- Why the event-bus (voice) input path never passes a `session_id`: there
  is exactly one ambient conversation stream from the device's own
  microphone (`011`-`013`'s design), so `IntentRouterRuntime._on_
  transcription` calls `route()` with no `session_id` override, landing in
  `DEFAULT_SESSION_ID` — unchanged from `015`, no edit needed to that
  module at all.
- Why the REST path *can* pass one: `POST /api/v1/intent/route` is
  explicitly a multi-purpose fallback (`015`'s own "Input paths"
  section) — a typed-command UI, a test harness, or multiple simultaneous
  callers could each want their own independent conversation, so
  `IntentRouteRequest.session_id` defaults to `DEFAULT_SESSION_ID` but
  isn't required to be it.
- `app/main.py`: constructs `SessionMemoryService(max_turns=settings.
  session_memory_max_turns, ttl_seconds=settings.session_memory_ttl_
  seconds)` in `create_app()` (no DB access, safe at construction time,
  same tier as the voice runtimes' own constructors), stores it on
  `app.state.session_memory_service`, and passes it into the
  `IntentRouterService` construction that already existed for `015`. No
  `start()`/`stop()`, no `lifespan()` change: `SessionMemoryService` has no
  background task and no event-bus subscription of its own — it's a
  passive collaborator `IntentRouterService.route()` calls into
  synchronously, so there's nothing to start or stop.

## Database

None — see Persistence decision above.

## APIs

- `POST /api/v1/intent/route` — body now accepts an optional `session_id`
  (`str`, non-blank, ≤128 chars, default `"default"`) alongside `015`'s
  existing `text` field. Response shape unchanged. `422` for a blank/
  over-length `session_id`, same as `text`.
- `GET /api/v1/intent/status` — unchanged from `015`.
- No new endpoints (see Non-goals re: introspection).

## WebSocket Events

None new. `intent_events` (from `015`) is unchanged; session memory is
recorded as a side effect of `route()`, not published as an event of its
own.

## Configuration

Two new env-only settings (`app/core/config.py`), same deployment-knob
tier as `011`/`012`'s audio-buffer settings, not DB-overridable — see
Non-goals:

| Setting | Env var | Type | Default |
|---|---|---|---|
| Max turns per session | `SESSION_MEMORY_MAX_TURNS` | `int` (1-100) | `10` |
| Session inactivity TTL | `SESSION_MEMORY_TTL_SECONDS` | `float` (≥1.0) | `300.0` |

## Testing

- **Unit**: `test_session_memory_service.py` — recording/reading turns,
  independent sessions, max-turns eviction (oldest dropped first),
  active-intent tracking (set on a recognized turn, overwritten by a later
  recognized turn, *not* cleared by an unrecognized one), TTL eviction
  (via an injectable fake clock — a session expires after the TTL window,
  survives access within it, and a new turn resets the window), and
  `clear_session`. `test_intent_router_service.py` gained a
  `TestSessionMemoryIntegration` class: routing without a
  `session_memory` is unchanged from `015`; a matched/unmatched/raising-
  handler route is recorded with the right fields; `session_id` defaults
  correctly and threads independent sessions.
- **Integration** (`test_intent_api.py`): `POST /api/v1/intent/route`
  records into the real, process-wide `session_memory_service` reachable
  via `app.state`; an explicit `session_id` keeps two conversations
  (`"alice"`/`"bob"`) isolated from each other and from the default
  session; a blank `session_id` is rejected (422); the existing real-app
  `TranscriptionEvent` test was extended to also assert the voice path's
  turn lands in `DEFAULT_SESSION_ID`.
- **E2E**: not applicable — no frontend change.

## Manual QA

1. `POST /api/v1/intent/route {"text": "hello"}` twice, then confirm (via
   a short Python REPL against the running process, or a temporary debug
   log) that `app.state.session_memory_service.get_recent_turns("default")`
   has two turns.
2. `POST /api/v1/intent/route {"text": "hello", "session_id": "alice"}`
   and `{"text": "what time is it", "session_id": "bob"}` — confirm each
   session's `get_active_intent()` reflects only its own conversation.
3. Set `SESSION_MEMORY_TTL_SECONDS=5` in `.env`, route once, wait 6
   seconds, route again with the same `session_id` — confirm the earlier
   turn is gone (a fresh session started, not an error).
4. `POST /api/v1/intent/route {"text": "hello", "session_id": "   "}` —
   confirm `422`.
5. Restart the backend process — confirm all previously recorded session
   memory is gone (expected, see Persistence decision), and the app still
   boots and routes normally.

## Acceptance Criteria

- Works on Raspberry Pi, Linux, Windows, and Docker.
- No paid services required.
- Feature is independently testable without real audio hardware, the
  `voice` extras, or a database.
- Dark/light themes: not applicable — no UI in this pass.

## Definition of Done

- `backend/app/domain/session_memory.py`,
  `app/services/session_memory_service.py`, `app/services/
  intent_router_service.py` (extended), `app/api/v1/endpoints/intent.py`
  (extended), `app/core/config.py` (two new settings), `app/main.py`
  wiring, `.env.example` updated.
- Backend tests: `test_session_memory_service.py` (new),
  `test_intent_router_service.py` (extended), `test_intent_api.py`
  (extended) — 100% coverage on every new module; full suite at 309
  passed (the same 9 pre-existing environment-dependent failures already
  documented since `031`/`032`/`015` — this dev venv has the `voice`
  extras genuinely installed, which those specific tests' own docstrings
  require to be *absent* to exercise their real fail-soft path — not a
  regression introduced here).
- `make lint && make test` green (backend; no frontend changes in this
  feature).
- `ROADMAP.md`'s Phase 3 updated (`016` done; `033_Context_Memory`/
  `034_Search` remain not started).

## Sources

- This repo's own `008_Settings`/`015_Intent_Router` precedent — the
  primary source: the "in-memory now, persistence is a separate later
  feature if actually needed" reasoning mirrors `008`'s own explicit
  ahead-of-schedule DB decision (made deliberately, documented, not
  silent) in the opposite direction — here, choosing *not* to persist,
  for symmetrically explicit reasons.

## Git

Branch `feature/016-session-memory` (on top of `feature/015-intent-router`).
Conventional commits. CHANGELOG updated.
