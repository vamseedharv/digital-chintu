# 093 Backup

Status: **implemented** — see
[docs/features/036_Backup_Restore.md](../../features/036_Backup_Restore.md)
for the full "why" writeup. This document is the domain-area reference;
the feature doc is the authoritative source.

## Purpose

Full-instance export/import — the live SQLite database, every file
under `035_File_Manager`'s sandbox, and a manifest — bundled into a
single versioned zip archive, so a self-hoster can move instances or
recover from failure without any paid backup service.

## Context

By Phase 9, the DB schema (Alembic, since Phase 4's `017_Reminders`) is
stable enough to back up meaningfully — 10 real tables across
migrations `0001`–`0010`. No backup mechanism existed before this
feature; a self-hoster's only recovery option was their own ad hoc file
copy of `data/chintu.db`.

## User Stories

- As a self-hoster, I can download a full backup of my instance from the
  admin panel with one click, and store it wherever I choose (external
  drive, another machine, a cloud drive I control).
- As a self-hoster recovering from a failed disk or moving to new
  hardware, I can upload a previous backup and have my database and
  files restored exactly as they were, without hand-editing SQLite files.
- As a self-hoster who accidentally uploads a corrupt or unrelated file,
  the restore is rejected cleanly before anything about my live instance
  changes — I don't have to worry about a bad upload silently breaking
  my running instance.

## Functional Requirements

See `036_Backup_Restore.md`'s own "Scope"/"Backend Design"/"APIs"
sections for the full specification.

## Non-functional Requirements

- Cross platform: pure stdlib (`sqlite3`, `zipfile`, `tempfile`), no new
  dependency — works identically on Raspberry Pi, Linux, Windows, Docker.
- No paid subscriptions: the archive is a local download; where it's
  stored afterward is the operator's own choice.
- Offline-first where practical: fully local, no network call to any
  external service.

## UI

- Dark mode / light mode: inherited from existing `Card`/`Button`
  components, no new styling surface.
- Glassmorphism: unchanged — reuses the admin panel's existing visual
  language.
- Responsive: the section is a single `Card` in the admin panel's
  existing responsive grid.
- Accessibility: labelled file input (`<label htmlFor>`), button text
  communicates state (`Preparing backup…`/`Restoring…`), errors surfaced
  via `role="alert"` text, matching the rest of the admin panel.

## Backend

- FastAPI: `GET /admin/backup`, `POST /admin/backup/restore` in
  `app/api/v1/endpoints/admin.py`, gated by the existing
  `require_admin_session` dependency.
- Clean Architecture: `app/domain/backup.py` (pure domain — manifest
  shape, format version, exception hierarchy) → `app/services/backup_service.py`
  (the only service layer involved — no repository, since this feature
  reads/writes the database file itself rather than going through the
  ORM).
- Service Layer: `BackupService` is the sole owner of archive
  create/validate/restore logic; the endpoint layer only translates
  outcomes to HTTP responses.
- Repository Layer: not used by this feature — see above.

## Database

No new table. Reads/writes the existing SQLite file directly via
`sqlite3`'s online backup API — see `036_Backup_Restore.md`'s "Why
SQLite's own online backup API" for why the ORM session isn't used here.

## APIs

See `036_Backup_Restore.md`'s "APIs" section for the full request/
response contract of both endpoints.

## WebSocket Events

None.

## Configuration

`BACKUP_MAX_ARCHIVE_BYTES` (env-only, default 500 MiB) — see
`036_Backup_Restore.md`'s "Configuration".

## Test Plan

See `036_Backup_Restore.md`'s "Testing" section for the full breakdown
(16 unit tests against `BackupService` directly, 8 integration tests
against the real HTTP API, 5 frontend tests).

## Manual QA

See `036_Backup_Restore.md`'s "Manual QA" section.

## Claude Code Prompt

See the original brief quoted in `036_Backup_Restore.md`'s Git history
(`feature/036-backup-restore`).

## Definition of Done

See `036_Backup_Restore.md`'s "Definition of Done".
