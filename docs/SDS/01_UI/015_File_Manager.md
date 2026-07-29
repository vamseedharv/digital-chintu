# 015 File Manager

Status: **implemented** — see
[docs/features/035_File_Manager.md](../../features/035_File_Manager.md)
for the full design rationale, including the "Security design" section
(path-traversal defense) also mirrored in
[docs/architecture/06_SECURITY.md](../../architecture/06_SECURITY.md)'s
own "Sandboxed file access" section. This document is the domain-area
reference; the feature doc is the authoritative "why."

## Purpose

A sandboxed file browser — upload, list, download, and delete files
under a single operator-configured directory — reachable from a
Dashboard widget and a dedicated full-page browser, the same
compact-tile-plus-expand-link split `027_Photo_Frame`/
`028_Media_Controller` already established.

## Context

`FILE_MANAGER_ROOT` is env-only and unconfigured by default, same
posture as `PHOTO_FRAME_DIRECTORY`/`SEARCH_PROVIDER_URL` — the feature
degrades to a friendly "not configured" state everywhere rather than
being reachable-but-broken. `030_Dynamic_UI`'s widget-registry
mechanism is exactly what the new `"files"` dashboard widget id plugs
into (appended to `DASHBOARD_WIDGET_IDS`, auto-visible for any
existing user via that feature's own forward-compatible
reconciliation — no migration needed).

## User Stories

- As a user, I can see a preview of my sandboxed files on the
  Dashboard, and open a full browser to manage them.
- As a user, I can navigate into subdirectories via a breadcrumb trail.
- As a user, I can upload a file, download an existing one, and delete
  one I no longer need.
- As an operator, I can be confident that no request — however
  malformed — can ever read or write outside the one directory I
  configured.

## Functional Requirements

1. `app/domain/files.py` — `FileEntry`, `FileManagerError`,
   `FileManagerProvider` Protocol.
2. `app/core/files/local_directory_provider.py`'s
   `LocalDirectoryFileProvider` — the only real adapter; see the
   architecture doc's "Sandboxed file access" section for the full
   `_safe_join` containment design.
3. `app/services/file_manager_service.py`'s `FileManagerService` —
   filename/size validation, outcome-specific exceptions.
4. `GET /api/v1/files/status`, `GET /api/v1/files`,
   `POST /api/v1/files/upload`, `DELETE /api/v1/files`,
   `GET /api/v1/files/content`.
5. `frontend-dashboard/src/api/files.ts`/`useFileManager.ts`.
6. `components/dashboard/FilesWidget.tsx` (compact tile) and
   `routes/FileManagerPage.tsx` (full browser, registered at `/files`
   in `app/router.tsx`).

## Non-functional Requirements

- Cross platform — no new native dependency (`python-multipart` is
  pure Python).
- No paid subscriptions — a local-filesystem-only feature, no external
  service.
- Fails soft — unconfigured/missing/permission-denied all resolve to a
  distinct, friendly UI state, never an unhandled exception.
- **Path-traversal-safe by construction** — see the architecture doc's
  "Sandboxed file access" section; every filesystem-touching operation
  funnels through one containment choke point regardless of nesting
  depth.

## UX Flow

Dashboard → Files widget (read-only preview + "Open") → `/files` full
page (breadcrumb + list + upload + per-file download/delete) → "Back
to dashboard" returns to `/`. Mirrors `027_Photo_Frame`'s/
`028_Media_Controller`'s own tile-to-fullscreen-and-back flow.

## UI Components

`FilesWidget` (extends `WidgetCard`), `FileManagerPage` (extends
`VoiceSurface`, reuses `EmptyState`/`Button`/`Text`) — no new shared
primitive introduced.

## Backend Design

See [docs/features/035_File_Manager.md](../../features/035_File_Manager.md)'s
own "Backend Design" section.

## Database

None — a stateless filesystem read/write.

## APIs

See [docs/features/035_File_Manager.md](../../features/035_File_Manager.md)'s
own "APIs" table.

## WebSocket Events

None.

## Configuration

`FILE_MANAGER_ROOT`, `FILE_MANAGER_MAX_UPLOAD_BYTES`,
`FILE_MANAGER_MAX_LIST_ENTRIES` — all env-only.

## Test Plan

See the feature doc's own "Testing" section — unit (provider +
service, including the required path-traversal attack-case matrix),
integration (API, including the same attack cases exercised through
the real HTTP layer), and frontend unit tests. No E2E — an opt-in,
env-only-configured feature, same as `027_Photo_Frame`/`034_Search`.

## Manual QA

See the feature doc's own "Manual QA" section.

## Claude Code Prompt

See [docs/features/035_File_Manager.md](../../features/035_File_Manager.md)
for the original brief.

## Definition of Done

See the feature doc's own "Definition of Done" section.
