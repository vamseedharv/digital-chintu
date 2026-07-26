# 043 Notes

Status: **Implemented** — see [docs/features/021_Notes.md](../../features/021_Notes.md)
for the full design record (the in-app-search-vs-034 decision, API,
database schema, testing). This document is a shorter, structure-
following summary; the feature doc is authoritative where the two could
ever disagree.

## Purpose

A simple, durable, searchable free-text notes list for the household —
write a note (with an optional title), find it again by searching, edit
or delete it, from the Dashboard.

## Context

Builds directly on `019_Todo`'s/`020_Shopping_List`'s repository/
service/API pattern and the Alembic setup `008_Settings` introduced.
Read `docs/features/021_Notes.md`'s "Precondition check" before touching
this feature — it documents the explicit decision that in-app note
search is its own mechanism (a query filter on `GET /api/v1/notes`), not
a merge into `034_Search`'s web-only `SearchService`/`SearchWidget`.

## User Stories

- As a user, I write a note with just body text and see it on the
  Dashboard immediately.
- As a user, I can optionally title a note; untitled notes show a body
  preview as their label instead.
- As a user, I search my notes by any word in the title or body and see
  only the matches, live as I type.
- As a user, I edit a note inline or delete it, without leaving the
  Dashboard.

## Functional Requirements

See `docs/features/021_Notes.md`'s "Functional Requirements" — CRUD,
optional/clearable `title`, required `body`, an in-app `?q=` search
filter.

## Non-functional Requirements

- Cross platform (Raspberry Pi, Linux, Windows, Docker).
- No paid subscriptions.
- Offline-first where practical — entirely local/DB-backed; search is a
  local SQL filter, no external dependency.

## UI

- Dark mode / light mode (Tailwind `dark:` conventions, same as every
  other widget).
- Glassmorphism (`Card`/`WidgetCard`).
- Responsive (same dashboard grid every widget participates in).
- Accessibility: labeled form controls, `aria-label`s on icon-only
  actions, same pattern `TodoWidget`/`ShoppingListWidget` already use.

## Backend

- FastAPI, Clean Architecture, Service Layer, Repository Layer — see
  `docs/features/021_Notes.md`'s "Backend Design".

## Database

`notes` table — see `docs/features/021_Notes.md`'s "Database" and
[docs/architecture/03_DATABASE_DESIGN.md](../../architecture/03_DATABASE_DESIGN.md)'s
own `notes` entry. No dedicated search-index table or column — search
filters the existing `title`/`body` columns directly.

## APIs

`GET`/`POST`/`GET/{id}`/`PATCH`/`DELETE /api/v1/notes[/{id}]`, with
`GET` accepting an optional `?q=` in-app search parameter — see
`docs/features/021_Notes.md`'s "APIs".

## WebSocket Events

None — see `docs/features/021_Notes.md`'s "WebSocket Events".

## Configuration

None — no runtime options, no new settings; same as `019_Todo`/
`020_Shopping_List`.

## Testing

Unit (`test_note_repository.py` — including a dedicated search-filter
test class, `test_note_service.py`, `NotesWidget.test.tsx`) and
integration (`test_notes_api.py` — including its own search-filter test
class) — see `docs/features/021_Notes.md`'s "Testing" for full detail.
No E2E suite was added for this feature.

## Manual QA

See `docs/features/021_Notes.md`'s "Manual QA".

## Claude Code Prompt

(Historical — kept for reference.) Implement this feature end-to-end
without breaking previous features. Update tests, documentation,
changelog, and provide a conventional commit message.

## Definition of Done

See `docs/features/021_Notes.md`'s "Definition of Done" — met.
