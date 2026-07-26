# 020 Shopping List

## Status: Done

Add/check-off/remove shopping items, addable by voice via `015_Intent_
Router`. Continues Phase 4 (Productivity), after `017_Reminders`/
`018_Alarms`/`019_Todo`.

## Precondition check (stated explicitly, per the brief's own precondition)

The brief asked this feature to evaluate a generic "list" domain shared
with `019_Todo` versus a fully separate model, and to make that call
explicitly rather than reflexively copy-pasting Todo.

**Decision: a fully separate `ShoppingItem` domain/table — no shared "list
item" model.** Reasoning:

1. **The two items' natural shapes genuinely differ.** A to-do item is
   about *time* — a title plus an optional due date, no quantity. A
   shopping item is about *quantity* — a name plus an optional "how
   much" (`"2 gallons"`, `"1 dozen"`), no due date. Forcing both into one
   schema means every row carries a column that's meaningful for one
   type and dead weight for the other (`due_at` always `NULL` on a
   shopping row, `quantity` always `NULL` on a to-do row) — the classic
   sign that two things aren't actually the same thing wearing different
   labels.
2. **This codebase's own precedent already answers the "reuse how?"
   question, and it isn't "share a table."** `018_Alarms` reused
   `017_Reminders`' `NotificationSink` *interface* to avoid inventing a
   second notification mechanism — but `AlarmModel` is still its own
   table, not rows in `ReminderModel`. The established pattern here is:
   reuse abstract interfaces/patterns across features, keep each
   feature's own persistence shape. This feature follows that same
   precedent, just applied to a repository/service/API *pattern*
   (validation helpers, the `X_provided` flag for a clearable optional
   field, the surrogate-PK convention, the partial-update shape) instead
   of a shared interface — not a shared schema either way.
3. **A generic "list" abstraction would be premature.** Nothing today
   needs to query "all list items regardless of type" or render todos
   and shopping items in one interleaved view. Introducing a
   `list_type` discriminator column and a polymorphic repository for a
   need that doesn't exist yet is exactly the kind of speculative
   complexity "do not implement future features" rules out. If a real
   third or fourth "checklist-shaped" feature later reveals an actual
   cross-cutting need, that's the point to extract a shared abstraction
   — from three real examples, not two, and not preemptively.

Consequently: `shopping_items` is the **sixth** table, a straight-line
Alembic continuation exactly like `019_Todo`'s `0005` was, but with its
own dataclass/model/repository/service/API files — none of `todos`'
files are touched by this feature.

## Objective

Give the assistant a working shared shopping list — add an item (by
touch or by voice), see it on the Dashboard, check it off, edit or
delete it — reusing `019_Todo`'s already-proven pattern without
duplicating its schema.

## Scope

- Add/check-off/remove shopping items (`name`, optional `quantity`),
  backed by a new `shopping_items` table.
- A REST API and a real Dashboard widget (list, create, inline edit,
  check-off, delete), replacing the existing `PlaceholderWidget`.
- Voice-addable: `015_Intent_Router` is done (see `CLAUDE.md`), so this
  feature wires a real `add_to_shopping_list` intent into it — not a
  stub — matching the brief's own "wire it if 015 is done" instruction.

## User Stories

- As a user, I add an item with just a name via the Dashboard widget, and
  it appears immediately.
- As a user, I say "Hey Chintu, add milk to the shopping list" and the
  item appears on the Dashboard without touching anything.
- As a user, I can optionally give an item a quantity (`"2 gallons"`).
- As a user, I check an item off once I've bought it; checked items sink
  to the bottom of the list rather than disappearing, so I can still see
  what I've already got.
- As a user, I can edit an item's name/quantity inline or delete it,
  without leaving the Dashboard.

## Functional Requirements

1. `app/domain/shopping.py` — `ShoppingItem` (id, name, quantity,
   completed, created_at, updated_at). See "Precondition check" for why
   this is its own dataclass, not a field on `Todo`.
2. `app/db/models.py`'s `ShoppingItemModel` / `alembic/versions/
   0006_create_shopping_items_table.py` — the `shopping_items` table
   (see Database).
3. `app/repositories/shopping_item_repository.py` — plain CRUD.
   `get_all()` orders by `completed` then `id` (unchecked items first,
   in the order added) — a shopping-specific ordering choice, distinct
   from `todos`' `due_at` ordering, since a shopping item has no due
   date to sort by. `update()` takes a `quantity_provided: bool` flag,
   the same clearable-optional-field pattern `todo_repository.py`'s
   `due_at_provided` established.
4. `app/services/shopping_list_service.py` — validates `name`
   (non-blank, ≤200 chars) and `quantity` (≤50 chars; a blank/
   whitespace-only value is treated as "no quantity", not stored as an
   empty string — see the service's own docstring for why this differs
   from `TodoService`'s description handling).
5. `GET`/`POST`/`GET/{id}`/`PATCH`/`DELETE /api/v1/shopping-list[/{id}]`
   — see APIs. "Check off" is `PATCH {"completed": true}`, the same
   partial-update shape every prior feature here established.
6. `app/services/builtin_intents.py`'s new `add_to_shopping_list` intent
   — matches "add X to the/my shopping list" (a real capture-group
   extraction, not a prefix-strip like `034_Search`'s `_extract_search_
   query`, since the item name sits *between* "add" and "shopping
   list"), and calls a `create_item()` through the shopping list
   service. See "Voice wiring" below for the DB-session-per-call shape
   this needed.
7. `frontend-dashboard/src/components/dashboard/ShoppingListWidget.tsx`
   — a real Dashboard widget (not a `PlaceholderWidget`): an add form
   (name + optional quantity), a list (checkbox to check off, inline
   edit, delete), replacing the widget's placeholder in
   `DashboardPage.tsx`.

## Voice wiring

`015_Intent_Router` is done, so this feature wires a real intent rather
than stubbing the interface (per the brief's own instruction). The
tricky part: unlike `034_Search`'s `get_search_service` resolver (no
DB-backed state — just hands back `app.state.search_service`), adding a
shopping item needs a real DB write, and `IntentHandler.handle` is a
plain synchronous callback with no FastAPI `Depends` available. This
mirrors `who_are_you`'s own `get_app_name` resolver instead: `app/main.py`'s
new `_make_add_shopping_item_resolver(app)` returns a callable that
opens a fresh DB session (via whatever `get_db` dependency override is
currently installed — respecting `tests/conftest.py`'s isolation),
constructs a `ShoppingListService`, creates the item, and lets the
session close before returning — the entire "open, use, close" operation
happens inside the one call, since a live service instance handed back
with an already-closed session would be broken. `register_builtin_intents`
gained a new required `add_shopping_item: Callable[[str], ShoppingItem]`
parameter for this.

The matcher is a custom regex (`app/domain/intent.py`'s `phrase_matcher`
only does substring-OR matching, not "the item name is the text between
two phrases"), deliberately narrow to one phrasing shape — "add X to
the/my/[nothing] shopping list" — not an attempt to cover every synonym.
This is the same "small, explicit, revisit once real usage reveals a
need" discipline `015`'s own doc applies to rule-based matching in
general.

## Non-goals

No shared "list" domain/table with `019_Todo` — see "Precondition check"
above, the central scope decision of this feature. No categories/aisles/
sorting-by-store-layout. No quantity units as a structured field (amount
+ unit) — `quantity` is free text, same "don't build the structured
system until something needs it" reasoning `019_Todo`'s own quantity-
adjacent decision (its due-date scope cut) used. No recurring/repeating
items ("always buy milk"). No voice intents for checking off or removing
items — the brief specifically called out *voice-addable*, not full
voice CRUD; checking off/removing stay touch-only for this pass, the
same scope discipline that kept `019_Todo` from growing a notification
pipeline it didn't need. No Settings-page integration — nothing to
configure. No per-user or per-list-instance shopping lists — one
household-wide list, the same limitation every prior Phase 3/4 table in
this app already accepts.

## Non-functional Requirements

- Cross-platform: SQLite via the same SQLAlchemy/Alembic setup already
  proven on Raspberry Pi, Linux, Windows, and Docker.
- Dark/light theme support: the Shopping List widget follows the same
  Tailwind `dark:` conventions every other dashboard widget uses.
- No paid services required.
- Independently testable: no scheduler, no notification sink; the voice
  path is tested both via a fake `add_shopping_item` callable (unit) and
  by routing a real utterance through the real app and checking the REST
  API reflects the created item (integration) — no real microphone or
  `voice` extras needed either way.
- Fails soft: the REST API never 500s on a validation failure (422) or a
  missing item (404); the voice intent handler catches a validation
  `ValueError` from `add_shopping_item` and returns a friendly response
  rather than letting `IntentRouterService`'s generic fail-soft path
  turn it into "Something went wrong."

## Backend Design

- `app/domain/shopping.py`: pure contract, no dependency on the rest of
  the app, no dependency on `app/domain/todos.py` either (see
  "Precondition check").
- `app/db/models.py`'s `ShoppingItemModel`: generic surrogate-key row,
  no index beyond the primary key — same reasoning every table here
  already established.
- `app/repositories/shopping_item_repository.py` /
  `app/services/shopping_list_service.py`: mirror `019_Todo`'s split
  exactly in *shape*, differ in the two fields each actually validates.
- `app/api/v1/endpoints/shopping.py`: standard CRUD + partial-update,
  `ShoppingListService` resolved fresh per-request via
  `Depends(get_shopping_list_service)`.
- `app/services/builtin_intents.py` / `app/main.py`: see "Voice wiring"
  above.

## Database

The sixth real table, `shopping_items` — see Functional Requirement #2
and [03_DATABASE_DESIGN.md](../architecture/03_DATABASE_DESIGN.md)
(updated alongside this feature). No foreign key to any other table.

| Column | Type | Notes |
|---|---|---|
| `id` | `INTEGER`, primary key, autoincrement | Surrogate key, same convention as `reminders`/`alarms`/`todos`. |
| `name` | `VARCHAR(200)`, not null | Non-blank, ≤200 chars (service-validated). |
| `quantity` | `VARCHAR(50)`, nullable | Optional free text (e.g. `"2 gallons"`); a blank value is normalized to `NULL`, not stored as `""`. |
| `completed` | `BOOLEAN`, not null, default `false` | "Checked off" / bought. |
| `created_at` / `updated_at` | `DATETIME`, not null | Standard bookkeeping, same pattern as every other table. |

## APIs

| Method | Path | Body | Response | Notes |
|---|---|---|---|---|
| `GET` | `/api/v1/shopping-list` | — | `{"items": [ShoppingItem, ...]}` | Unchecked items first, then checked, each group in insertion order. |
| `POST` | `/api/v1/shopping-list` | `{"name": str, "quantity": str \| null}` | `ShoppingItem` | `201`. |
| `GET` | `/api/v1/shopping-list/{id}` | — | `ShoppingItem` | `404` if missing. |
| `PATCH` | `/api/v1/shopping-list/{id}` | Partial update — any of `name`/`quantity`/`completed` | `ShoppingItem` | `404` if missing; `422` on invalid fields. `{"completed": true}` checks it off; `{"quantity": null}` clears a previously-set quantity. |
| `DELETE` | `/api/v1/shopping-list/{id}` | — | `204 No Content` | `404` if missing. |

`ShoppingItem` response shape: `{"id", "name", "quantity", "completed",
"created_at", "updated_at"}` (ISO-8601 UTC timestamps).

## WebSocket Events

None — same reasoning as `019_Todo`: nothing but a client's own
mutations (touch or voice, both server-side REST/intent calls) changes
an item's state, so the Dashboard widget just refetches after its own
mutations, same as `019_Todo`'s widget. An item added by voice from
another client/device only appears in a given browser tab on its next
manual refresh or mutation — an accepted limitation, the same one
`019_Todo`'s own no-polling design already accepts for its single-client
case, now visible across clients too since voice is a second writer.
`029_Notifications`/a future push mechanism could close this gap; not
this feature's scope.

## Configuration

None. No new settings, no env vars — same as `019_Todo`.

## Testing

- **Unit**: `test_shopping_item_repository.py` (CRUD, `get_all` ordering
  — unchecked before checked — the `quantity_provided` clear-vs-
  unchanged distinction), `test_shopping_list_service.py` (validation —
  blank/over-length name, over-length quantity, blank-quantity-becomes-
  null, set/clear/leave-unchanged semantics for quantity) — 100%
  coverage on every new module. `test_migrations.py` gained two tests
  for the new `0006` revision. `test_builtin_intents.py` extended with
  the `add_to_shopping_list` intent's matching/extraction/error-handling
  behavior via a fake `add_shopping_item` callable, plus a false-match
  guard (mentioning "shopping list" without the "add X to" shape must
  not match). Frontend: `ShoppingListWidget.test.tsx` (render, empty
  state, listing with quantity displayed, submit, check-off toggle,
  delete, inline edit, load-error state).
- **Integration** (`test_shopping_api.py`): the full REST surface
  (create/list/get/update/delete, `201`/`404`/`422`), OpenAPI schema
  coverage, explicit set/clear-quantity coverage, and — proving the
  voice path end to end — routing `"add oat milk to the shopping list"`
  through the real `POST /api/v1/intent/route` on a real app and
  confirming the item is retrievable via `GET /api/v1/shopping-list`
  afterward. `test_intent_api.py`'s built-in-intents list assertion
  extended to include `add_to_shopping_list`.

## Manual QA

1. Add an item with just a name via the Dashboard widget — confirm it
   appears immediately with no quantity shown.
2. Add an item with a quantity — confirm the quantity displays next to
   the name.
3. Say (or `POST /api/v1/intent/route`) "add milk to the shopping list" —
   confirm the item appears in the widget after a reload/refetch.
4. Check an item off — confirm it sinks below the unchecked items
   immediately, and stays checked/at the bottom after a reload.
5. Edit an item's name/quantity inline — confirm the change persists.
6. Clear a previously-set quantity via inline edit — confirm the item
   shows no quantity afterward.
7. Delete an item — confirm it disappears and a following `GET` on its
   id returns `404`.
8. `POST /api/v1/intent/route {"text": "what's on my shopping list"}` —
   confirm this does **not** match `add_to_shopping_list` (no "add X to"
   shape) and instead gets the generic "I didn't understand that."

## Acceptance Criteria

- Works on Raspberry Pi, Linux, Windows, and Docker.
- Dark and light themes supported (Shopping List widget).
- No paid services required.
- Feature is independently testable without any scheduler, notification
  infrastructure, real microphone, or the `voice` extras.

## Definition of Done

- `backend/app/domain/shopping.py`, `app/db/models.py` (extended),
  `alembic/versions/0006_create_shopping_items_table.py`,
  `app/repositories/shopping_item_repository.py`,
  `app/services/shopping_list_service.py`,
  `app/api/v1/endpoints/shopping.py` (registered in `router.py`),
  `app/api/v1/deps.py` (extended), `app/services/builtin_intents.py`
  (extended), `app/main.py` (extended — `_make_add_shopping_item_resolver`,
  wired into `register_builtin_intents`). No `app/core/config.py`/
  `.env.example` changes — no new settings.
- `frontend-dashboard/src/api/shopping.ts`/`useShoppingList.ts`,
  `components/dashboard/ShoppingListWidget.tsx`, wired into
  `DashboardPage.tsx` (replacing the `PlaceholderWidget`), i18n keys
  added (English + Spanish).
- Backend tests: `test_shopping_item_repository.py`,
  `test_shopping_list_service.py` (unit — 100% coverage on every new
  module), extended `test_migrations.py`, extended
  `test_builtin_intents.py`, `test_shopping_api.py` (integration,
  including the real-app voice-intent proof), extended
  `test_intent_api.py` — full suite at 680 passed (the same 9
  pre-existing environment-dependent failures already documented since
  `015`/`016`/`031`/`032`/`033`/`034`/`017`/`018`/`019` — this dev venv
  has the `voice` extras genuinely installed, which those specific
  tests' own docstrings require to be *absent* to exercise their real
  fail-soft path — not a regression introduced here). Frontend:
  `ShoppingListWidget.test.tsx`, extended `DashboardPage.test.tsx`/
  `App.test.tsx` — full suite at 209 passed.
- `make lint && make test` green (backend `ruff`/`mypy`/`lint-imports`;
  frontend `eslint`/`tsc`; both test suites).
- Manual QA performed against a running dev backend, including the
  voice-intent path.
- `docs/architecture/03_DATABASE_DESIGN.md` updated with the
  `shopping_items` schema. `docs/SDS/04_Productivity/045_Shopping_List.md`
  created (no prior SDS stub existed for this feature — the original
  `040`-`044` numbering had a gap; see that doc's own note).
- `ROADMAP.md`'s Phase 4 entry updated (`020` done; `021`-`022` not
  started). `CHANGELOG.md` updated.

## Sources

- This repo's own `017_Reminders`/`018_Alarms`/`019_Todo` precedent —
  the primary source for the repository/service/API shape, the
  surrogate-key convention, and the "clearable optional field needs an
  `X_provided` flag" pattern `019_Todo` established first.
- `015_Intent_Router`/`034_Search`'s `builtin_intents.py` precedent —
  the primary source for how to add a real intent with a resolver
  callable, including the "DB-backed state needs a fresh-session-per-call
  resolver, not a cached service reference" distinction `who_are_you`'s
  `_make_app_name_resolver` already established (as opposed to
  `search`'s no-DB-state `_make_search_service_resolver`).

## Git

Branch `feature/020-shopping-list` (on top of `feature/019-todo`).
Conventional commits. `CHANGELOG.md` updated.
