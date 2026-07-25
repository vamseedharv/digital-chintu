# 061 Context Memory

Status: **implemented** — see
[docs/features/033_Context_Memory.md](../../features/033_Context_Memory.md)
for the full design rationale (the persistence decision, why this landed
in Phase 3 rather than Phase 4, data-minimization reasoning). This
document is the domain-area reference; the feature doc is the
authoritative "why."

## Purpose

Durable, cross-session storage for user preferences learned over time and
recurring patterns — retrievable by `015_Intent_Router` and any other
feature needing personalization, without every caller re-teaching the
assistant the same thing on every restart.

## Context

Builds on `008_Settings`' DB/Alembic setup (the same SQLite-via-
SQLAlchemy engine, the same generic key/value table shape) and sits
alongside `016_Session_Memory`, which deliberately stays in-memory and
per-process. The split: `016` is *what just happened in this
conversation* (recent turns, cleared on restart); `033` is *what's been
learned about the household over time* (durable facts, survives a
restart). Both are consulted the same way by a future intent handler —
neither is "more important" than the other, they answer different
questions.

## User Stories

- As a developer building a Phase 4/5 intent that personalizes its
  response, I call `ContextMemoryService.remember(key, value,
  source=...)` once, and `recall(key)` on every later call — the value
  survives a backend restart.
- As an operator, I can list everything the assistant has learned
  (`GET /api/v1/context`) and forget one fact or everything
  (`DELETE /api/v1/context/{key}` / `DELETE /api/v1/context`) — nothing is
  retained that isn't inspectable or revocable through the same API.
- As a developer/tester, I exercise the full retrieval/write API without
  a microphone, without the `voice` extras, and without the intent
  router's own runtime running.

## Functional Requirements

1. Accept facts from any caller via `ContextMemoryService.remember()` —
   no fixed enum of valid keys (contrast `SettingKey`); any feature can
   introduce a new *kind* of fact without a code change here.
2. Persist each fact keyed by a caller-chosen string, with an optional
   provenance `source` tag, `created_at` preserved across updates, and
   `updated_at` refreshed on every change.
3. Expose a full CRUD-ish REST surface: list all, get one, upsert one,
   delete one, delete all (see APIs below) — the last two exist
   specifically for data minimization (see Non-functional Requirements).
4. Bound stored values (`value` ≤1000 chars, `source` ≤64 chars) — this is
   a store for small, explicit facts, not a transcript archive.
5. Be retrievable by the intent router: a future handler resolves
   `ContextMemoryService` fresh per call, the same pattern `_make_app_
   name_resolver` (`app/main.py`) already established for Settings — no
   new plumbing needed in `IntentRouterService`/`builtin_intents.py`
   itself (proven by a test-only handler in
   `test_context_api.py`, not a shipped built-in intent — see `033`'s own
   Non-goals).

## Non-functional Requirements

- Cross platform — SQLite via the same SQLAlchemy/Alembic setup already
  proven on Raspberry Pi, Linux, Windows, and Docker.
- No paid subscriptions — no cloud storage/API of any kind.
- Offline-first where practical — trivially true; a local SQLite file,
  no network involved.
- Data minimization: bounded value sizes, no automatic bulk-copying from
  `016_Session_Memory`'s conversation history, and a "forget everything"
  capability always available — see
  [docs/architecture/06_SECURITY.md](../../architecture/06_SECURITY.md)'s
  Context Memory decision.

## UI

Not applicable — this feature is backend-only (see `033`'s Non-goals).

## Backend

- FastAPI: `app/api/v1/endpoints/context.py` (five endpoints, see APIs).
- Clean Architecture: `app/domain/context_memory.py` (pure `ContextFact`)
  -> `app/services/context_memory_service.py` (validation, verb-based API)
  -> `app/repositories/context_memory_repository.py` (plain CRUD against
  `context_facts`).
- Service Layer: `ContextMemoryService` — `remember`/`recall`/
  `recall_all`/`forget`/`forget_all`.
- Repository Layer: `ContextMemoryRepository` — mirrors
  `settings_repository.py`'s own scope (no business rules).

## Database

`context_facts` table (`033_Context_Memory`) — see
[03_DATABASE_DESIGN.md](../../architecture/03_DATABASE_DESIGN.md) for the
full schema. Migration: `backend/alembic/versions/0002_create_context_
facts_table.py`, on top of `0001_create_settings_table`.

## APIs

| Method | Path | Body | Response |
|---|---|---|---|
| `GET` | `/api/v1/context` | — | `{"facts": [ContextFact, ...]}` |
| `GET` | `/api/v1/context/{key}` | — | `ContextFact` (`404` if missing) |
| `PUT` | `/api/v1/context/{key}` | `{"value": str, "source": str \| None}` | `ContextFact` (upsert) |
| `DELETE` | `/api/v1/context/{key}` | — | `204` (`404` if missing) |
| `DELETE` | `/api/v1/context` | — | `{"deleted_count": int}` |

## WebSocket Events

None — see `033`'s Non-goals.

## Configuration

None. No env vars, no Settings keys — unlike `016_Session_Memory`'s
`SESSION_MEMORY_MAX_TURNS`/`SESSION_MEMORY_TTL_SECONDS`, there's no
TTL/eviction concept here; durability is the entire point.

## Testing

- **Unit**: `tests/unit/test_context_memory_repository.py`,
  `test_context_memory_service.py`. `test_migrations.py` gained coverage
  for the new `0002` revision (upgrade creates the table; `downgrade
  0001` removes only it, leaving `settings` intact).
- **Integration**: `tests/integration/test_context_api.py` — full REST
  surface, validation, OpenAPI coverage, and a test-only intent handler
  proving retrievability by the router.
- **E2E**: not applicable (no frontend).

## Manual QA

See `docs/features/033_Context_Memory.md`'s own Manual QA checklist,
including a full backend process restart proving persistence — not
duplicated here.

## Claude Code Prompt

Implement this feature end-to-end without breaking previous features.
Update tests, documentation, changelog, and provide a conventional commit
message. *(Fulfilled — see `docs/features/033_Context_Memory.md`, Status:
Done.)*

## Definition of Done

Production-ready: implemented, tested (100% coverage on every new
module), documented, and durable across a real process restart — see
`docs/features/033_Context_Memory.md`'s own Definition of Done for the
complete file list and verification results.
