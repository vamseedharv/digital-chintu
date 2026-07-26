# 045 Shopping List

Status: **Implemented** — see [docs/features/020_Shopping_List.md](../../features/020_Shopping_List.md)
for the full design record (the shared-vs-separate-model decision, API,
database schema, voice wiring, testing). This document is a shorter,
structure-following summary; the feature doc is authoritative where the
two could ever disagree.

> **Numbering note**: the original SDS scaffolding seeded `040_Reminders`
> through `044_Calendar` but skipped a Shopping List entry entirely
> (there is no `043_Shopping_List.md` — `043` went to Notes instead).
> This document fills that gap as `045`, the next available number in
> this folder, rather than renumbering anything already in place.

## Purpose

A shared household shopping list — add an item (by touch or by voice),
optionally note a quantity, check it off once bought, edit or delete it,
from the Dashboard.

## Context

Builds on `019_Todo`'s repository/service/API pattern and the Alembic
setup `008_Settings` introduced, but is deliberately its **own** table,
not a shared model with `todos` — read
`docs/features/020_Shopping_List.md`'s "Precondition check" before
touching this feature for the full reasoning. Also the first feature to
wire a real intent into `015_Intent_Router` beyond `034_Search`'s own
built-in — "add X to the shopping list" creates a real item through the
same REST-backed service a touch interaction would use.

## User Stories

- As a user, I add an item with a name (and optionally a quantity) and
  see it on the Dashboard immediately.
- As a user, I say "add milk to the shopping list" and the item appears
  without touching anything.
- As a user, I check an item off once bought; it sinks to the bottom of
  the list rather than disappearing.
- As a user, I edit an item inline or delete it, without leaving the
  Dashboard.

## Functional Requirements

See `docs/features/020_Shopping_List.md`'s "Functional Requirements" —
CRUD + check-off, optional/clearable `quantity`, a real voice-add intent.

## Non-functional Requirements

- Cross platform (Raspberry Pi, Linux, Windows, Docker).
- No paid subscriptions.
- Offline-first where practical — entirely local/DB-backed; the voice
  path uses the same on-device, rule-based intent router `015` already
  established (no cloud NLU).

## UI

- Dark mode / light mode (Tailwind `dark:` conventions, same as every
  other widget).
- Glassmorphism (`Card`/`WidgetCard`).
- Responsive (same dashboard grid every widget participates in).
- Accessibility: labeled form controls, `aria-label`s on icon-only
  actions, same pattern `TodoWidget`/`RemindersWidget` already use.

## Backend

- FastAPI, Clean Architecture, Service Layer, Repository Layer — see
  `docs/features/020_Shopping_List.md`'s "Backend Design".

## Database

`shopping_items` table — see `docs/features/020_Shopping_List.md`'s
"Database" and
[docs/architecture/03_DATABASE_DESIGN.md](../../architecture/03_DATABASE_DESIGN.md)'s
own `shopping_items` entry.

## APIs

`GET`/`POST`/`GET/{id}`/`PATCH`/`DELETE /api/v1/shopping-list[/{id}]` —
see `docs/features/020_Shopping_List.md`'s "APIs". Also extends
`015_Intent_Router`'s existing `POST /api/v1/intent/route` surface with
a new recognized intent (`add_to_shopping_list`) rather than a new
endpoint of its own.

## WebSocket Events

None — see `docs/features/020_Shopping_List.md`'s "WebSocket Events" for
the accepted cross-client staleness limitation this implies for items
added by voice.

## Configuration

None — no runtime options, no new settings; same as `019_Todo`.

## Testing

Unit (`test_shopping_item_repository.py`, `test_shopping_list_service.py`,
extended `test_builtin_intents.py`, `ShoppingListWidget.test.tsx`) and
integration (`test_shopping_api.py`, including a real-app voice-intent
proof; extended `test_intent_api.py`) — see
`docs/features/020_Shopping_List.md`'s "Testing" for full detail. No E2E
suite was added for this feature.

## Manual QA

See `docs/features/020_Shopping_List.md`'s "Manual QA".

## Claude Code Prompt

(Historical — kept for reference.) Implement this feature end-to-end
without breaking previous features. Update tests, documentation,
changelog, and provide a conventional commit message.

## Definition of Done

See `docs/features/020_Shopping_List.md`'s "Definition of Done" — met.
