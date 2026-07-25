# 033 Context Memory

## Status: Done

Durable, cross-session context — user preferences learned over time and
recurring patterns — stored via the DB/Alembic setup `008_Settings`
established, retrievable by `015_Intent_Router` and any other feature
needing personalization. Closes out Phase 3 (AI & Context) alongside
`015`/`016`/`034_Search` (`034` remains not started).

## Precondition check (stated explicitly, per this feature's own brief)

The brief's precondition asked to check whether this is the first feature
needing real, cross-restart persistence in this repo, since
[ROADMAP.md](../../ROADMAP.md)'s Phase 4 entry and
[BACKLOG.md](../../BACKLOG.md)'s "Resolved ahead of schedule" note both
frame Phase 4 (`017_Reminders`/`018_Alarms`) as where the *second* real DB
model/table was expected to land, on top of `008_Settings`' first one.

**It isn't the first — `008_Settings` already made that decision — but it
is the second table, and it lands in Phase 3, not Phase 4.** This is the
same kind of explicit, ahead-of-schedule call `008` itself made (not a
silent one): `016_Session_Memory` deliberately stayed in-memory (see its
own "Persistence decision") precisely *because* short-term conversational
context doesn't need to survive a restart — but "user preferences learned
over time" and "recurring patterns" (this feature's actual scope) are, by
definition, the opposite: data that's worthless if it doesn't survive a
restart. Context Memory is a natural, early consumer of the durable
storage `008` already built, independent of Phase 4's own reason for
needing persistence (reminders/alarms need a scheduler-backed due-date
row, a different shape and a different trigger — see
[ROADMAP.md](../../ROADMAP.md)'s Phase 4 entry, updated alongside this
feature). Phase 4 now reuses both the Alembic setup *and* the
now-proven-out "second table" pattern this feature establishes, rather
than either being novel when Phase 4 starts.

## Objective

Give the intent router (and any other feature that wants to personalize
its behavior) a durable place to store and retrieve small, named facts
about the household/assistant — distinct from `016_Session_Memory`'s
short-term, in-process conversation history, which is explicitly *not*
meant to survive a restart.

## Scope

- A generic, durable key/value fact store (`context_facts` table),
  the same "new fact is a new row, never a schema migration" shape
  `008_Settings`' table already established — but with an arbitrary,
  caller-chosen key, not a fixed enum (see Backend Design).
- Repository + service layers (`ContextMemoryRepository`/
  `ContextMemoryService`) mirroring `SettingsRepository`/`SettingsService`'s
  own split of plain data access vs. validation/business rules.
- A REST retrieval/write API (`/api/v1/context`) — the surface other
  features (a future frontend, a plugin, an external caller) use over
  HTTP.
- Retrievability from the intent router — proven via tests, not via
  shipping a new built-in intent that consumes it (see Non-goals).

## User Stories

- As a developer building a Phase 4/5 intent that personalizes its
  response (e.g. "what's my favorite team" -> "the Warriors"), I call
  `ContextMemoryService.remember(key, value, source=...)` once a
  preference is learned, and `recall(key)` later — the value survives a
  backend restart, unlike `016_Session_Memory`'s per-process store.
- As an operator, `GET /api/v1/context` shows me everything the assistant
  has learned and retained, and `DELETE /api/v1/context/{key}` /
  `DELETE /api/v1/context` let me forget one fact or everything — nothing
  is retained that can't be inspected or erased through the same API that
  wrote it (see Non-functional Requirements' data-minimization note).
- As a developer testing without a microphone or the `voice` extras, I
  exercise the same REST API directly — no dependency on any of Phase 2's
  voice pipeline.

## Functional Requirements

1. `app/domain/context_memory.py` — `ContextFact` (key, value, source,
   created_at, updated_at). Pure, framework-independent.
2. `app/db/models.py` — `ContextFactModel` (`context_facts` table): `key`
   (`VARCHAR(128)`, primary key, arbitrary caller-chosen string — not a
   fixed enum like `SettingKey`), `value` (`TEXT`, not null), `source`
   (`VARCHAR(64)`, nullable — optional provenance tag), `created_at`/
   `updated_at` (`DATETIME`, not null).
3. `backend/alembic/versions/0002_create_context_facts_table.py` — the
   second migration, on top of `0001_create_settings_table`.
4. `app/repositories/context_memory_repository.py` —
   `ContextMemoryRepository`: `get`, `get_all` (ordered by key),
   `set` (upsert, preserves the original `created_at` on update),
   `delete`, `clear_all`. No business rules — mirrors
   `settings_repository.py`'s own scope.
5. `app/services/context_memory_service.py` — `ContextMemoryService`:
   `remember(key, value, *, source=None)`, `recall(key)`,
   `recall_all()`, `forget(key)`, `forget_all()`. Validates `key`
   (non-blank, ≤128 chars), `value` (non-blank, ≤1000 chars), and
   `source` (non-blank if provided, ≤64 chars) before persisting — see
   Non-functional Requirements' data-minimization note for why these
   bounds exist.
6. `app/api/v1/endpoints/context.py` / `app/api/v1/deps.py`'s
   `get_context_memory_service` — see APIs below. No `app.state`
   singleton and no `main.py` change: `ContextMemoryService` is
   constructed fresh per-request via `Depends`, exactly like
   `SettingsService` — there's no in-process state to hold onto between
   requests (unlike `016`'s `SessionMemoryService`, which *is* the
   in-process state).

## Non-goals

No new intent handler that actually consumes context memory (e.g. no
real "what's my favorite team" built-in) — this feature is the durable
*store* and its retrieval API, not a specific feature that personalizes
its behavior with it; inventing one now would be exactly the "do not
implement future features" scope creep this feature's own brief rules
out. Retrievability "by the intent router" is proven with a test-only
`IntentHandler` registered on a throwaway `IntentRouterService` inside
`test_context_api.py`, resolving `ContextMemoryService` the same way a
real future handler would (see Testing) — not a product-shipped
capability. No automatic pattern-detection or learning algorithm — this
feature stores whatever a caller explicitly decides to `remember()`;
deciding *what* counts as a preference or a recurring pattern worth
keeping is each writing feature's own logic, not this one's (same
"rule/keyword, not ML, until a real need proves itself" discipline
`015`'s own "Routing approach" already applied to intent matching). No
per-user scoping — one household-wide fact store, no concept of "user"
yet, same limitation `008_Settings` already documented for itself
(`037_User_Profiles` is unstarted; every client reads/writes the same
facts). No automatic migration/import of `016_Session_Memory`'s
conversation turns into durable facts — the two stores stay independent;
a future feature could bridge them deliberately, this one doesn't do it
implicitly. No WebSocket events, no React UI, no Settings-page
integration — this feature is backend-only, a REST retrieval surface for
other backend features/external callers, per its own scope.

## Non-functional Requirements

- Cross-platform: SQLite via the same SQLAlchemy/Alembic setup already
  proven on Raspberry Pi, Linux, Windows, and Docker.
- No paid services required.
- Independently testable: no dependency on real audio hardware, the
  `voice` extras, or the intent router's own runtime — a plain
  request/response REST API and a directly-testable service/repository
  pair.
- **Data minimization / least privilege**
  (docs/architecture/06_SECURITY.md): `value` (≤1000 chars) and `source`
  (≤64 chars) are bounded — this store is for small, explicit, named
  facts a caller deliberately decides are worth keeping long-term, never
  a bulk copy of raw conversation transcripts. `GET /api/v1/context`
  (list everything stored) and `DELETE /api/v1/context`/
  `DELETE /api/v1/context/{key}` (forget everything / forget one fact)
  exist specifically so stored data is always inspectable and revocable
  through the same API surface that wrote it. Still no authentication —
  same household-wide, no-per-user-scoping limitation already accepted
  for Settings — anyone with API access can read or erase it; an accepted
  limitation until real auth/`037_User_Profiles` exists, not something
  this feature can fix on its own (see
  docs/architecture/06_SECURITY.md's "Not implemented yet").

## Backend Design

- `app/domain/context_memory.py`: pure `ContextFact` dataclass, no
  dependency on the rest of the app.
- `app/db/models.py`'s `ContextFactModel`: same generic key/value shape as
  `SettingModel`, but `key` is an arbitrary caller-chosen string rather
  than a fixed `SettingKey` enum member — a new *kind* of fact never
  requires a code change here, only a new key a caller decides to use.
- `app/repositories/context_memory_repository.py`: plain CRUD, no
  validation — mirrors `settings_repository.py`'s own split. `set()`
  preserves `created_at` across an update (only touches `value`/`source`;
  `updated_at`'s `onupdate` fires automatically, the same
  SQLAlchemy-column-default mechanism `SettingModel` already relies on).
- `app/services/context_memory_service.py`: validates before delegating
  to the repository — `remember`/`recall`/`recall_all`/`forget`/
  `forget_all`, a small, memorable verb-based API rather than generic
  `get`/`set` naming, since "context memory" is the domain language this
  feature is actually about.
- `app/api/v1/deps.py`'s `get_context_memory_service`: constructs a fresh
  `ContextMemoryService(ContextMemoryRepository(db))` per request, exactly
  `get_settings_service`'s own shape — no `main.py`/`app.state` change
  needed (see Functional Requirement #6).
- Retrieval by the intent router: no changes to
  `app/services/intent_router_service.py`/`builtin_intents.py`/
  `app/main.py`'s intent-router wiring were needed for this. A future
  handler wanting a stored fact resolves `ContextMemoryService` fresh per
  call, exactly the pattern `main.py`'s `_make_app_name_resolver` already
  established for `SettingsService` (see `015_Intent_Router.md`'s own
  Backend Design) — proven directly in
  `test_context_api.py`'s `test_a_registered_intent_handler_can_recall_a_
  stored_context_fact` (see Testing), not by shipping a new built-in
  intent (see Non-goals).

## Database

The second real table, `context_facts` — see Functional Requirement #2
and [03_DATABASE_DESIGN.md](../architecture/03_DATABASE_DESIGN.md) (updated
alongside this feature with the full schema). No foreign key to
`settings` — the two tables are unrelated; nothing has needed to join them.

## APIs

| Method | Path | Body | Response | Notes |
|---|---|---|---|---|
| `GET` | `/api/v1/context` | — | `{"facts": [ContextFact, ...]}` | Every stored fact, ordered by key. |
| `GET` | `/api/v1/context/{key}` | — | `ContextFact` | `404` if `key` isn't stored. |
| `PUT` | `/api/v1/context/{key}` | `{"value": str, "source": str \| None}` | `ContextFact` | Upsert — creates or overwrites. |
| `DELETE` | `/api/v1/context/{key}` | — | `204 No Content` | `404` if `key` isn't stored. |
| `DELETE` | `/api/v1/context` | — | `{"deleted_count": int}` | Forgets every fact — data minimization "clear all". |

`ContextFact` response shape: `{"key": str, "value": str, "source": str |
None, "created_at": str, "updated_at": str}` (ISO-8601 timestamps).
`value` (1-1000 chars) and `source` (1-64 chars if provided) are
validated; blank/over-length values are `422`. `key` is validated the
same way (non-blank, ≤128 chars) even though it arrives as a path
parameter rather than a body field — a blank/over-length `key` is also
`422`, not an unhandled error.

## WebSocket Events

None — see Non-goals.

## Configuration

None new. No env vars, no Settings keys — this feature has no runtime
knobs of its own (unlike `016_Session_Memory`'s `SESSION_MEMORY_MAX_TURNS`/
`SESSION_MEMORY_TTL_SECONDS`; there's no TTL/eviction concept here, since
durability is the entire point).

## Testing

- **Unit**: `test_context_memory_repository.py` (get/get_all/set/delete/
  clear_all against a real in-memory SQLite `db_session`, upsert
  preserving `created_at`, ordering, independent-session visibility —
  same pattern `test_settings_repository.py` already uses),
  `test_context_memory_service.py` (validation of key/value/source
  length and blankness, whitespace stripping, remember/recall/forget
  round-trips). `test_migrations.py` gained two tests: `upgrade head`
  creates `context_facts` with the expected columns, and
  `downgrade 0001` removes only `context_facts` while leaving `settings`
  intact (proving the two migrations are independently reversible, not
  just collectively).
- **Integration** (`test_context_api.py`): the full REST surface (get/
  put/list/delete/delete-all, 404s, 422s for blank/over-length key or
  value), OpenAPI schema coverage, and
  `test_a_registered_intent_handler_can_recall_a_stored_context_fact` —
  proving retrievability "by the intent router" with a test-only
  `IntentHandler` on a throwaway `IntentRouterService`, without shipping
  a new built-in intent (see Non-goals and Backend Design).
- **E2E**: not applicable — no frontend change.

## Manual QA

1. `PUT /api/v1/context/favorite_team {"value": "Warriors", "source":
   "manual-qa"}` — confirm `200` with the stored fact echoed back,
   including `created_at`/`updated_at`.
2. `GET /api/v1/context/favorite_team` — confirm the same value comes
   back.
3. Restart the backend process (same `DATABASE_URL` file) — confirm
   `GET /api/v1/context/favorite_team` still returns the fact, unlike
   `016_Session_Memory`'s data, which is expected to be gone after a
   restart.
4. `GET /api/v1/context` — confirm it lists everything stored.
5. `DELETE /api/v1/context/favorite_team` — confirm `204`, then confirm a
   following `GET` on the same key is `404`.
6. `DELETE /api/v1/context` after storing a few facts — confirm
   `{"deleted_count": N}` and an empty list afterward.

## Acceptance Criteria

- Works on Raspberry Pi, Linux, Windows, and Docker.
- No paid services required.
- Feature is independently testable without real audio hardware, the
  `voice` extras, or the intent router's own runtime.
- Dark/light themes: not applicable — no UI in this pass.

## Definition of Done

- `backend/app/domain/context_memory.py`, `app/db/models.py` (extended),
  `alembic/versions/0002_create_context_facts_table.py`,
  `app/repositories/context_memory_repository.py`,
  `app/services/context_memory_service.py`,
  `app/api/v1/endpoints/context.py` (registered in `router.py`),
  `app/api/v1/deps.py` (extended).
- Backend tests: `test_context_memory_repository.py`,
  `test_context_memory_service.py` (unit — 100% coverage on every new
  module), `test_migrations.py` (extended), `test_context_api.py`
  (integration) — full suite at 356 passed (the same 9 pre-existing
  environment-dependent failures already documented since `031`/`032`/
  `015`/`016` — this dev venv has the `voice` extras genuinely installed,
  which those specific tests' own docstrings require to be *absent* to
  exercise their real fail-soft path — not a regression introduced here).
- `make lint && make test` green (backend; no frontend changes in this
  feature).
- Manual QA performed against a real migrated SQLite file, including a
  full process restart proving persistence (see Manual QA above).
- `docs/architecture/03_DATABASE_DESIGN.md` updated with the
  `context_facts` schema. `docs/SDS/06_AI/061_Context.md` fleshed out.
- `ROADMAP.md`'s Phase 4 entry corrected (the "first *new* model on top of
  Alembic" now happened in Phase 3, not Phase 4 — see Precondition check)
  and `BACKLOG.md`'s "Resolved ahead of schedule" section gained a second
  entry documenting this, mirroring `008_Settings`' own precedent.

## Sources

- This repo's own `008_Settings`/`016_Session_Memory` precedent — the
  primary source: the generic key/value table shape, the
  repository/service split, and the "decide persistence scope explicitly,
  document why, don't silently follow or silently break the roadmap's
  assumed sequencing" discipline all come directly from those two
  features, applied in the opposite direction from `016` (choosing *to*
  persist, for symmetrically explicit reasons).

## Git

Branch `feature/033-context-memory` (on top of `feature/016-session-memory`).
Conventional commits. CHANGELOG updated.
