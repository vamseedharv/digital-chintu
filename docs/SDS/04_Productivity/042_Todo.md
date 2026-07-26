# 042 Todo

Status: **Implemented** — see [docs/features/019_Todo.md](../../features/019_Todo.md)
for the full design record (scope decisions, API, database schema,
testing). This document is a shorter, structure-following summary; the
feature doc is authoritative where the two could ever disagree.

## Purpose

A simple, durable to-do list for the household — add an item, optionally
give it a due date, mark it done, edit or delete it, from the Dashboard.

## Context

Builds directly on `017_Reminders`/`018_Alarms`'s repository/service/API
pattern and the Alembic setup `008_Settings` introduced. Read
`docs/features/019_Todo.md`'s "Precondition check" before touching this
feature — it documents the explicit decision that due dates here are
**not** wired to any notification/scheduler mechanism, unlike a reminder.

## User Stories

- As a user, I add a to-do item with a title (and optionally a due date)
  and see it on the Dashboard immediately.
- As a user, I mark an item complete, edit it inline, or delete it,
  without leaving the Dashboard.
- As a user, an item past its due date and not yet complete is visually
  flagged as overdue.

## Functional Requirements

See `docs/features/019_Todo.md`'s "Functional Requirements" — CRUD +
complete, optional/clearable `due_at`, no scheduler coupling.

## Non-functional Requirements

- Cross platform (Raspberry Pi, Linux, Windows, Docker).
- No paid subscriptions.
- Offline-first where practical — a to-do list is entirely local/DB-backed,
  no external dependency at all.

## UI

- Dark mode / light mode (Tailwind `dark:` conventions, same as every
  other widget).
- Glassmorphism (`Card`/`WidgetCard`).
- Responsive (same dashboard grid every widget participates in).
- Accessibility: labeled form controls, `aria-label`s on icon-only
  actions, same pattern `RemindersWidget`/`AlarmsWidget` already use.

## Backend

- FastAPI, Clean Architecture, Service Layer, Repository Layer — see
  `docs/features/019_Todo.md`'s "Backend Design".

## Database

`todos` table — see `docs/features/019_Todo.md`'s "Database" and
[docs/architecture/03_DATABASE_DESIGN.md](../../architecture/03_DATABASE_DESIGN.md)'s
own `todos` entry.

## APIs

`GET`/`POST`/`GET/{id}`/`PATCH`/`DELETE /api/v1/todos[/{id}]` — see
`docs/features/019_Todo.md`'s "APIs".

## WebSocket Events

None — see `docs/features/019_Todo.md`'s "WebSocket Events" for why even
polling (which `RemindersWidget` uses) isn't needed here.

## Configuration

None — no runtime options, no assistant-name coupling; unlike
`017`/`018` this feature introduces zero new settings.

## Testing

Unit (`test_todo_repository.py`, `test_todo_service.py`,
`TodoWidget.test.tsx`) and integration (`test_todos_api.py`) — see
`docs/features/019_Todo.md`'s "Testing" for full detail. No E2E suite
was added for this feature (the existing `tests/e2e/` suite is
unaffected by it).

## Manual QA

See `docs/features/019_Todo.md`'s "Manual QA".

## Claude Code Prompt

(Historical — kept for reference.) Implement this feature end-to-end
without breaking previous features. Update tests, documentation,
changelog, and provide a conventional commit message.

## Definition of Done

See `docs/features/019_Todo.md`'s "Definition of Done" — met.
