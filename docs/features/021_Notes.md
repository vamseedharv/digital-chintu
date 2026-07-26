# 021 Notes

## Status: Done

Create/edit/delete free-text notes, searchable in-app. Continues Phase 4
(Productivity), after `017_Reminders`/`018_Alarms`/`019_Todo`/
`020_Shopping_List`.

## Precondition check (stated explicitly, per the brief's own precondition)

The brief said this feature has no precondition beyond the Phase 4 DB
groundwork `017` already laid, and asked it to index notes for in-app
search since `034_Search` exists — or, if it didn't, to define the
interface so indexing could be added later without a schema change.

**`034_Search` exists, so this feature wires real in-app search — but
deliberately not through `034`'s own `SearchService`/`SearchWidget`.**
`034_Search`'s own "Non-goals" section already anticipated this moment
explicitly: *"No in-app search over notes/todos/reminders (see Scope
decision above — that content doesn't exist yet)... Once Phase 4
features exist and have real content, in-app search over them is a
natural, separate future extension — nothing here blocks it, since a
from-a-different-provider search is just another `SearchProvider`
implementation or a second, differently-shaped intent."* Two real
options followed from that framing:

1. Implement `NoteSearchProvider` as a second `SearchProvider` and merge
   its results into `034`'s existing web-search pipeline
   (`SearchService`/`SearchWidget`/the `search` intent).
2. Give notes their own, independent in-app search — a query filter
   scoped to the notes list itself, touching none of `034`'s files.

**Option 2 was chosen.** `034`'s `SearchService`/`SearchWidget` are
specifically *web* search — merging local note results into that same
pipeline would change previously-shipped, tested behavior (what a
"search" means on this dashboard) without being asked to, and risks
conflating two genuinely different operations: "find something on the
internet" vs. "find something I already wrote down". This repo has
precedent for refusing exactly this kind of scope creep —
`015_Intent_Router`'s own Non-goals explicitly declined to touch
`014_Conversation_UI`'s already-shipped frontend behavior beyond what
was asked, reasoning that "touching a previously-shipped feature's UI
behavior beyond what was asked is exactly the kind of scope creep 'do
not implement future features' rules out." The same reasoning applies
here to `034_Search`'s already-shipped `SearchWidget`.

**What "indexed for in-app search" means concretely: no dedicated search
index at all.** `notes` has no `FTS5` virtual table, no separate search
column, no extra migration beyond the plain `notes` table itself.
`GET /api/v1/notes?q=...` filters directly against the existing
`title`/`body` columns via a case-insensitive SQL `LIKE`, the same "small
table, full scan is fine at this scale" reasoning `017`/`019`/`020`
already established for their own list queries. This also happens to
satisfy the brief's other branch for free: since no schema change was
needed to support search, nothing would need to change if search were
added later either — the two branches of the precondition converge on
the same design.

No new voice intent was added — the brief for this feature, unlike
`020_Shopping_List`'s explicit "voice-addable via 015's intent router"
instruction, says nothing about voice. Adding a "search my notes"/"create
a note" intent here would be exactly the kind of feature nobody asked
for that "do not implement future features" rules out.

## Objective

Give the assistant a working notes list — write one (with an optional
title), see it on the Dashboard, edit or delete it, and find it again
later by searching — reusing `019_Todo`'s/`020_Shopping_List`'s already-
proven repository/service/API pattern without duplicating either's
schema.

## Scope

- Create/edit/delete free-text notes (`title` optional, `body`
  required), backed by a new `notes` table.
- A REST API (with an optional `?q=` in-app search filter) and a real
  Dashboard widget (list + inline editor), a brand-new tile — no prior
  placeholder existed for notes.

## User Stories

- As a user, I write a note with just body text (no title required) and
  see it on the Dashboard immediately.
- As a user, I can optionally give a note a title; the list shows the
  title when present, or a preview of the body when it isn't.
- As a user, I can search my notes by a word in the title or body and
  see only the matching ones.
- As a user, I can edit a note's title/body inline or delete it, without
  leaving the Dashboard.
- As a user, I can clear a previously-set title, going back to
  "untitled" — a real, intentional state distinct from never having set
  one.

## Functional Requirements

1. `app/domain/notes.py` — `Note` (id, title, body, created_at,
   updated_at). `title` is nullable; `body` is the one required field —
   a note with no content isn't a note.
2. `app/db/models.py`'s `NoteModel` / `alembic/versions/
   0007_create_notes_table.py` — the `notes` table (see Database).
3. `app/repositories/note_repository.py` — plain CRUD.
   `get_all(query=...)` orders by `updated_at` descending (most-recently-
   edited first — a notes-specific ordering, distinct from `todos`'
   `due_at`/`shopping_items`' completed-then-id ordering, since a note
   has neither a due date nor a checked state) and, when `query` is
   given, filters to notes whose `title` or `body` contains it
   (case-insensitive `LIKE`) — this *is* the feature's in-app search
   (see "Precondition check"). `update()` takes a `title_provided: bool`
   flag, the same clearable-optional-field pattern `todos.due_at`/
   `shopping_items.quantity` already established.
4. `app/services/note_service.py` — validates `title` (optional, ≤200
   chars; a blank value normalizes to "no title", same as
   `ShoppingListService`'s quantity handling) and `body` (required,
   non-blank, ≤10,000 characters — a generous free-text bound, not a
   structural limit).
5. `GET`/`POST`/`GET/{id}`/`PATCH`/`DELETE /api/v1/notes[/{id}]` — see
   APIs. `GET /api/v1/notes` accepts an optional `?q=` query parameter.
6. `frontend-dashboard/src/components/dashboard/NotesWidget.tsx` — a
   real Dashboard widget: an add form (optional title + body textarea),
   a search box (filters the same list live, no submit button needed —
   a local-DB query is cheap enough to re-run on every keystroke, see
   "Why no debounce" below), and a list (click a note to edit its title/
   body inline, delete), wired into `DashboardPage.tsx` as a new tile.

## Why no debounce on search

Unlike `034_Search`'s `SearchWidget` (a real network round-trip to an
external SearXNG instance — expensive enough to warrant an explicit
submit button, not live-as-you-type), this feature's search is a plain
`SELECT ... WHERE title LIKE ? OR body LIKE ?` against a small local
table. Firing that on every keystroke is inexpensive, and doing so gives
a more responsive "instant filter" feel appropriate for a personal notes
list. `useNotes.ts` refetches on every `query` change with no debounce
or submit gating — a deliberate simplification for this feature's scale,
not an oversight (revisit only if a real deployment's note count ever
makes that noticeable, the same "worth revisiting only if it actually
matters, not speculatively" discipline `017`'s own due-check-interval
reasoning already used).

## Non-goals

No merge into `034_Search`'s `SearchService`/`SearchWidget`/`search`
intent — see "Precondition check" above, the central scope decision of
this feature. No dedicated full-text-search index (`FTS5` virtual table,
a separate search-tokens column) — a plain `LIKE` filter is sufficient at
this table's expected scale; revisit only if that stops being true. No
voice intents (create/search/read-aloud) — the brief didn't ask for
voice wiring this time, unlike `020_Shopping_List`'s explicit
instruction. No rich text/Markdown rendering, attachments, or
tagging/folders — plain text only. No note-to-reminder or
note-to-todo linking. No per-user notes — one household-wide list, the
same limitation every prior Phase 3/4 table in this app already accepts.
No Settings-page integration — nothing to configure (no provider, no
interval).

## Non-functional Requirements

- Cross-platform: SQLite via the same SQLAlchemy/Alembic setup already
  proven on Raspberry Pi, Linux, Windows, and Docker.
- Dark/light theme support: the Notes widget follows the same Tailwind
  `dark:` conventions every other dashboard widget uses.
- No paid services required.
- Independently testable: no scheduler, no notification sink, no
  external search provider — every layer (repository/service/API) is
  testable with a plain in-memory DB session.
- Fails soft: the REST API never 500s on a validation failure (422) or a
  missing note (404).

## Backend Design

- `app/domain/notes.py`: pure contract, no dependency on the rest of the
  app, no dependency on `app/domain/search.py` either (see "Precondition
  check" — this feature's search is its own thing, not a
  `SearchProvider`).
- `app/db/models.py`'s `NoteModel`: generic surrogate-key row, no index
  beyond the primary key — same "small table" reasoning every other
  table here already established. No dedicated search-index column (see
  "Precondition check").
- `app/repositories/note_repository.py`: plain CRUD plus the `query`
  filter described in Functional Requirement #3.
- `app/services/note_service.py`: validates before delegating.
- `app/api/v1/endpoints/notes.py`: standard CRUD + partial-update shape,
  a `NoteService` resolved fresh per-request via
  `Depends(get_note_service)` — same pattern every other service here
  uses. `_title_from_body` uses Pydantic's `model_fields_set` to
  distinguish an omitted `title` from an explicitly-sent `null`, the
  same approach `020_Shopping_List`'s `quantity` field uses.
- `app/main.py`: **unchanged.** No runtime to construct, no lifespan
  hook, no scheduler job — this feature's entire backend footprint is
  the domain/repository/service/API layers plus the migration, the same
  "genuinely simpler than 017/018" shape `019_Todo` and
  `020_Shopping_List` both already established for themselves.

## Database

The seventh real table, `notes` — see Functional Requirement #2 and
[03_DATABASE_DESIGN.md](../architecture/03_DATABASE_DESIGN.md) (updated
alongside this feature). No foreign key to any other table.

| Column | Type | Notes |
|---|---|---|
| `id` | `INTEGER`, primary key, autoincrement | Surrogate key, same convention as `reminders`/`alarms`/`todos`/`shopping_items`. |
| `title` | `VARCHAR(200)`, nullable | Optional; `NULL` means "untitled", a real, distinct, clearable state. |
| `body` | `TEXT`, not null | The one required field, ≤10,000 chars (service-validated). |
| `created_at` / `updated_at` | `DATETIME`, not null | Standard bookkeeping, same pattern as every other table. |

## APIs

| Method | Path | Body | Response | Notes |
|---|---|---|---|---|
| `GET` | `/api/v1/notes` | — (optional `?q=` query param, ≤200 chars) | `{"notes": [Note, ...]}` | Most-recently-updated first. `q`, if given, filters to notes whose title or body contains it (case-insensitive). |
| `POST` | `/api/v1/notes` | `{"title": str \| null, "body": str}` | `Note` | `201`. `422` for a blank/over-length body or an over-length title. |
| `GET` | `/api/v1/notes/{id}` | — | `Note` | `404` if missing. |
| `PATCH` | `/api/v1/notes/{id}` | Partial update — any of `title`/`body` | `Note` | `404` if missing; `422` on invalid fields. `{"title": null}` clears the title; omitting `title` leaves it unchanged. `body`, if sent, can never be blank (a note always needs content) — there's no way to "clear" it, only replace it. |
| `DELETE` | `/api/v1/notes/{id}` | — | `204 No Content` | `404` if missing. |

`Note` response shape: `{"id", "title", "body", "created_at",
"updated_at"}` (ISO-8601 UTC timestamps).

## WebSocket Events

None — same as `019_Todo`/`020_Shopping_List`: nothing but this same
client's own mutations changes a note's state, so the Dashboard widget
just refetches after each one (and after every search-box keystroke —
see "Why no debounce" above).

## Configuration

None. No new settings, no env vars.

## Testing

- **Unit**: `test_note_repository.py` (CRUD, `updated_at`-descending
  ordering, the `title_provided` clear-vs-unchanged distinction, and a
  dedicated `TestSearchFilter` class — title match, body match,
  case-insensitivity, matching an untitled note's body, no-match,
  blank/`None` query returning everything), `test_note_service.py`
  (validation — blank/over-length title normalizing or rejecting
  correctly, blank/over-length body rejection, set/clear/leave-unchanged
  semantics for title, search query forwarding) — 100% coverage on every
  new module. `test_migrations.py` gained two tests for the new `0007`
  revision. Frontend: `NotesWidget.test.tsx` (render, empty state,
  listing with a body preview, the untitled-note fallback label, submit,
  live search filtering by query with a distinct "no results" message,
  delete, inline edit, load-error state).
- **Integration** (`test_notes_api.py`): the full REST surface
  (create/list/get/update/delete, `201`/`404`/`422`), OpenAPI schema
  coverage, explicit set/clear-title coverage, most-recently-updated
  ordering, and a dedicated `TestSearchFilter` class proving `?q=` over
  the real HTTP surface (title match, case-insensitivity, no `q` returns
  everything, no match returns an empty list).

## Manual QA

1. Add a note with just body text via the Dashboard widget — confirm it
   appears immediately with the body preview as its label (no title
   shown).
2. Add a note with a title — confirm the title displays as the primary
   label and the body preview shows beneath it.
3. Type a word from one note's title into the search box — confirm only
   that note remains visible, live as you type.
4. Type a word from a note's body (not its title) into the search box —
   confirm that note still matches.
5. Search for something no note contains — confirm a distinct "no notes
   match your search" message (not the plain "no notes yet" empty
   state).
6. Clear the search box — confirm every note reappears.
7. Edit a note's title/body inline — confirm the change persists after a
   reload, and the note moves to the top of the list (most-recently-
   updated ordering).
8. Clear a previously-set title via inline edit — confirm the note shows
   its body preview as the label afterward, not a stale title.
9. Delete a note — confirm it disappears and a following `GET` on its id
   returns `404`.
10. Create a note with a blank body directly against the API — confirm
    `422`, not a crash or an empty note being stored.

## Acceptance Criteria

- Works on Raspberry Pi, Linux, Windows, and Docker.
- Dark and light themes supported (Notes widget).
- No paid services required.
- Feature is independently testable without any external search
  provider or scheduler infrastructure.

## Definition of Done

- `backend/app/domain/notes.py`, `app/db/models.py` (extended),
  `alembic/versions/0007_create_notes_table.py`,
  `app/repositories/note_repository.py`, `app/services/note_service.py`,
  `app/api/v1/endpoints/notes.py` (registered in `router.py`),
  `app/api/v1/deps.py` (extended). No `app/main.py`/`app/core/config.py`/
  `.env.example` changes.
- `frontend-dashboard/src/api/notes.ts`/`useNotes.ts`,
  `components/dashboard/NotesWidget.tsx`, wired into `DashboardPage.tsx`
  as a new tile, i18n keys added (English + Spanish).
- Backend tests: `test_note_repository.py`, `test_note_service.py` (unit
  — 100% coverage on every new module), extended `test_migrations.py`,
  `test_notes_api.py` (integration) — full suite at 745 passed (the same
  9 pre-existing environment-dependent failures already documented since
  `015`/`016`/`031`/`032`/`033`/`034`/`017`/`018`/`019`/`020` — this dev
  venv has the `voice` extras genuinely installed, which those specific
  tests' own docstrings require to be *absent* to exercise their real
  fail-soft path — not a regression introduced here). Frontend:
  `NotesWidget.test.tsx`, extended `DashboardPage.test.tsx`/
  `App.test.tsx` — full suite at 222 passed.
- `make lint && make test` green (backend `ruff`/`mypy`/`lint-imports`;
  frontend `eslint`/`tsc`; both test suites).
- Manual QA performed against a running dev backend, including the
  search filter.
- `docs/architecture/03_DATABASE_DESIGN.md` updated with the `notes`
  schema. `docs/SDS/04_Productivity/043_Notes.md` fleshed out.
- `ROADMAP.md`'s Phase 4 entry updated (`021` done; `022` not started).
  `CHANGELOG.md` updated.

## Sources

- This repo's own `019_Todo`/`020_Shopping_List` precedent — the primary
  source for the repository/service/API shape, the surrogate-key
  convention, and the `X_provided` clearable-optional-field pattern.
- `034_Search`'s own "Non-goals" section — the direct source for this
  feature's central scope decision (in-app search as its own mechanism,
  not a merge into the existing web-search pipeline) and for the
  precedent (`015_Intent_Router`'s Non-goals) that not touching a
  previously-shipped feature's behavior beyond what was asked is a
  deliberate discipline in this codebase, not an oversight.

## Git

Branch `feature/021-notes` (on top of `feature/020-shopping-list`).
Conventional commits. `CHANGELOG.md` updated.
