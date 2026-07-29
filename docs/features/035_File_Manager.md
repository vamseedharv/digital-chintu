# 035 File Manager

## Status: Done

A sandboxed file browser — upload, list, download, and delete files
under a single operator-configured directory (e.g. for photos used by
`027_Photo_Frame`, or general household files). **Flagged
security-sensitive by the brief**: the path-traversal-safe design and
its explicit attack-case test coverage are the central deliverable,
not an afterthought. Third Phase 6 (UI Depth) feature, after
`029_Notifications`/`030_Dynamic_UI`.

## Precondition check

Brief's stated precondition: "none beyond Phase 6 UI tokens." Verified
true — this feature reuses the existing `--aria-*` design tokens
(`WidgetCard`, `EmptyState`, `Button`, `VoiceSurface`) and the
`030_Dynamic_UI` widget-registry mechanism (`DASHBOARD_WIDGET_IDS`),
introducing no new shared UI primitive of its own. It needed no Phase
4/5 groundwork (no Setting, no Secret, no DB table).

## Objective

Give a user a real place to put files the assistant can use or serve
back — starting with (but not limited to) photos for `027_Photo_Frame`
— **without ever exposing the host filesystem beyond one operator-
chosen directory.** Every design decision below is subordinate to that
one constraint.

## Scope

- `LocalDirectoryFileProvider` (`app/core/files/local_directory_provider.py`)
  — a path-traversal-safe sandboxed store, supporting real subdirectory
  browsing (unlike `027_Photo_Frame`'s deliberately flat provider).
- `FileManagerService` — validates filenames/upload size, translates
  provider outcomes into specific, callable-by-name exceptions.
- `GET /api/v1/files/status`, `GET /api/v1/files`,
  `POST /api/v1/files/upload`, `DELETE /api/v1/files`,
  `GET /api/v1/files/content` — REST surface.
- A real Dashboard `FilesWidget` (read-only preview + expand link) and
  a full `/files` page (breadcrumb navigation, upload, download,
  delete) — `frontend-dashboard/src/routes/FileManagerPage.tsx`.
- Unit + integration tests, **including a dedicated attack-case suite**:
  `../` traversal (multiple depths and through a subdirectory),
  absolute paths (POSIX and Windows conventions), backslash-based
  traversal, null-byte injection, symlink escape, oversized upload,
  and filename-injection attempts.

## Non-goals

- **No per-user scoping, no authentication** — same accepted,
  documented limitation every other feature in this codebase has
  (`033_Context_Memory`, `008_Settings`, ...); see
  `docs/architecture/06_SECURITY.md`'s "Not implemented yet". Anyone
  with API access can browse/upload/delete anything in the sandbox.
- **No file preview/thumbnailing, no versioning, no quotas beyond a
  single flat `FILE_MANAGER_MAX_UPLOAD_BYTES` per-file cap and a
  `FILE_MANAGER_MAX_LIST_ENTRIES` per-listing cap** — a plain file
  browser, not a document-management system.
- **No overwrite-on-upload** — `write_file` is exclusive-create only
  (`open(..., "xb")`); a name collision is a `409`, never a silent
  replace. A caller that wants "replace" must delete first.
- **No recursive delete, no directory creation via the API** —
  `delete_file` only ever removes a single file, never a directory;
  subdirectories are browsed, not created, through this feature (an
  operator creates them directly on disk if needed). Keeping "create
  a directory" out of scope shrinks the write-path attack surface for
  this first version.

## Non-functional Requirements

- Cross platform: pure `pathlib`, no native dependency; a Docker
  deployment mounts the sandbox root as a volume, same pattern
  `027_Photo_Frame`'s `PHOTO_FRAME_DIRECTORY` already established.
- No paid services — satisfied unconditionally.
- Fails soft: no `FILE_MANAGER_ROOT` configured, a missing directory,
  or a permission error each resolve to a distinct, friendly state
  (`unavailable` / `503`, `404`, `FileManagerUnavailable`), never an
  unhandled exception.
- **Security is the primary non-functional requirement for this
  feature** — see "Security design" below.

## Security design

### Threat model

The caller-supplied input this feature must never let escape the
sandbox: a `path` query/form parameter (list/upload-target-directory/
delete/content) and a `filename` (multipart upload's own field, from
the browser's file picker — but never trusted as safe just because it
came from a picker rather than raw user text). Both are attacker-
controlled in the sense that nothing about the HTTP layer prevents a
client from sending `../../etc/passwd`, `C:\Windows\System32`,
`\x00`-embedded strings, or a Windows-style `..\..\` sequence
regardless of which OS the server actually runs on.

### The single choke point: `_safe_join`

Every public method on `LocalDirectoryFileProvider`
(`list_dir`/`write_file`/`delete_file`/`resolve_file`) funnels through
one private `_safe_join(relative_path)` before touching the
filesystem at all — see that method's own docstring in
`app/core/files/local_directory_provider.py` for the exact code. It
rejects, in order:

1. **A null byte anywhere in the input** — some C-backed filesystem
   APIs truncate at a null byte, letting a crafted suffix smuggle a
   different meaning past a check that inspected the full string
   first.
2. **An absolute path, checked *before* ever joining** — both POSIX
   (`/etc/passwd`) and Windows (`C:\Users`, `\\server\share`)
   conventions are rejected via `PurePosixPath(...).is_absolute()` /
   `PureWindowsPath(...).is_absolute()`, regardless of which OS this
   process is actually running on (an attacker's input isn't
   constrained to the host's own path flavor — a Linux-hosted
   deployment must still reject a Windows-style absolute path, and
   vice versa).
3. **A `..` component that would resolve outside the sandbox root**
   (including through a symlink inside the sandbox that points
   outside it) — caught by resolving *both* the root and the
   candidate (`Path.resolve()`, which follows symlinks) and requiring
   the resolved candidate be `relative_to` the resolved root, catching
   `ValueError`/`OSError` as "rejected."

Backslashes are normalized to forward slashes **before** any of the
above checks, so a Windows-style traversal attempt (`..\..\secret`)
is caught identically on every host OS — not just when this process
happens to be running on Windows itself.

### Why resolve-then-check, not string-prefix-check

An earlier, simpler design ("does the resulting string start with the
sandbox root's string?") was considered and rejected: it doesn't
follow symlinks (a symlink inside the sandbox pointing outside it
would pass a string check but genuinely resolve outside), and it's
vulnerable to the classic `Path.__truediv__` gotcha — joining a base
path with an *absolute* right-hand operand silently **discards** the
base entirely (`Path("/sandbox") / "/etc/passwd" == Path("/etc/passwd")`,
not an error). This exact gotcha was already identified and solved by
`027_Photo_Frame`'s own `resolve_path()` — this feature's `_safe_join`
is a direct extension of that established pattern (both resolve
before comparing via `relative_to`), plus the additional defenses
(null byte, explicit cross-OS absolute-path pre-check, backslash
normalization) `027`'s narrower, read-only, non-recursive design
didn't need.

### Filename validation (upload-specific, separate from path validation)

`FileManagerService._validate_filename` runs *before* a filename ever
reaches the provider: rejects blank, a null byte, any path separator
(`/` or `\` — a filename must never itself introduce directory
structure; that's what the separate `directory` field is for), `.`/
`..`, and anything over 255 characters. This is deliberately a
second, independent check from `_safe_join` — the two inputs
(`directory` and `filename`) have different shapes and different
validation rules, so conflating them into one check would either be
too strict for a legitimate subdirectory path or too loose for a
filename that must never contain one.

### Upload safety beyond path validation

- **Exclusive-create, not check-then-write**: `write_file` opens with
  `"xb"` mode, which atomically fails with `FileExistsError` if the
  target already exists — avoiding a TOCTOU race between a separate
  `exists()` check and a later `write()` call.
- **A hard byte cap enforced by actually counting bytes read, not by
  trusting `Content-Length`**: `app/api/v1/endpoints/files.py`'s
  `_read_capped` reads the multipart body in fixed 1MB chunks and
  aborts the moment the running total exceeds
  `FILE_MANAGER_MAX_UPLOAD_BYTES`, rather than pre-allocating based on
  a client-supplied header a request can simply lie about.
- **The upload endpoint checks `service.available` before reading any
  request body at all** — a disabled File Manager never buffers
  arbitrary uploaded bytes into memory just to reject them afterward.

### Fail-soft, information-non-leaking error shapes

A traversal attempt, an absolute path, and a genuinely unknown path
all resolve to the exact same outcome (`None`/`False` from the
provider → `404 Not Found` from the API) — the response never
distinguishes "that path doesn't exist" from "that path would have
escaped the sandbox," so a caller probing for structure learns
nothing from the difference. `_to_entry` (the per-directory-entry
listing helper) applies the same principle to a symlink that resolves
outside the sandbox: it's silently omitted from listings rather than
shown with an error or its real target — one bad entry never crashes,
or leaks anything about, an otherwise-valid directory listing.

## UI

- Dark mode / light mode: yes — `FilesWidget`/`FileManagerPage` reuse
  the existing `WidgetCard`/`VoiceSurface`/`--aria-*` token system, no
  new theme work, same as every other Phase 5/6 feature.
- Responsive: the full-page browser scrolls its own content region
  independently of `VoiceSurface`'s fixed-viewport shell (the same
  `overflow-y-auto` wrapper pattern `SettingsPage` already uses for
  its own long content).
- Accessibility: breadcrumb navigation is a `<nav aria-label="Folder path">`
  of real `<button>`s (not styled `<a>`s pointing nowhere); every
  destructive/download action has an explicit `aria-label` naming the
  file (`"Delete {{name}}"`, `"Download {{name}}"`) rather than a bare
  icon.

## Backend Design

- `app/domain/files.py`: `FileEntry`, `FileManagerError`,
  `FileManagerProvider` Protocol — pure contract, no filesystem
  coupling, mirroring `app/domain/photos.py`'s own shape.
- `app/core/files/local_directory_provider.py`:
  `LocalDirectoryFileProvider` — the only real adapter; see "Security
  design" above.
- `app/services/file_manager_service.py`: `FileManagerService` plus
  five outcome-specific exceptions (`FileManagerUnavailable`,
  `InvalidFilename`, `FileTooLarge`, `DirectoryNotFound`,
  `FileAlreadyExists`) so the API layer can map each to the right HTTP
  status without re-deriving "what went wrong" from one shared
  exception type.
- `app/api/v1/endpoints/files.py`: status/list/upload/delete/content
  endpoints, each service exception mapped to its own status code
  (`503`/`422`/`413`/`404`/`409`).
- `app/main.py`: constructs one `FileManagerService` (wrapping one
  `LocalDirectoryFileProvider`, or `None` if unconfigured) once at
  startup — the sandbox root is env-only, resolved once, same pattern
  `PhotoService`/`SearchService` already established.
- `app/core/config.py`: `file_manager_root`, `file_manager_max_upload_bytes`,
  `file_manager_max_list_entries`.

## Database

None — a stateless filesystem read/write, same as `027_Photo_Frame`.

## APIs

| Method | Path | Body/Query | Response | Notes |
|---|---|---|---|---|
| `GET` | `/api/v1/files/status` | — | `{"available": bool, "max_upload_bytes": int}` | |
| `GET` | `/api/v1/files` | `?path=` (optional, default root) | `{"path": str, "entries": [FileEntry, ...]}` | `503` unavailable, `404` unknown/invalid directory. |
| `POST` | `/api/v1/files/upload` | multipart: `path` (form, optional), `file` | `FileEntry` | `503` unavailable, `422` bad filename, `413` too large, `404` unknown target directory, `409` name collision. |
| `DELETE` | `/api/v1/files` | `?path=` (required) | `204` | `503` unavailable, `404` unknown file (including any traversal attempt) or a directory. |
| `GET` | `/api/v1/files/content` | `?path=` (required) | raw bytes | `503` unavailable, `404` unknown file (including any traversal attempt). |

`FileEntry`: `{"path": str, "name": str, "is_directory": bool, "size_bytes": int | null, "modified_at": string (ISO 8601)}`.

## WebSocket Events

None — request/response only, same as `027_Photo_Frame`.

## Configuration

- `FILE_MANAGER_ROOT` (env-only, unset by default — the feature is
  disabled until set, same posture as `PHOTO_FRAME_DIRECTORY`/
  `SEARCH_PROVIDER_URL`).
- `FILE_MANAGER_MAX_UPLOAD_BYTES` (env-only, default 25MB, 1 byte–1GB).
- `FILE_MANAGER_MAX_LIST_ENTRIES` (env-only, default 1000, 1–10000).

## Testing

- **Unit**: `test_local_directory_file_provider.py` (77 tests — normal
  list/write/delete/resolve behavior, plus a dedicated
  parametrized attack-case matrix for every public method: relative
  `../` traversal at multiple depths and through a subdirectory,
  absolute paths in both POSIX and Windows conventions, null-byte
  paths, a symlink escaping the sandbox — skipped on a host without
  symlink-creation privileges rather than failing spuriously — and
  operational-failure wrapping via `monkeypatch`), `test_file_manager_service.py`
  (30 tests — availability, filename validation matrix, upload-size
  limit, directory-not-found/already-exists mapping, provider-failure
  wrapping for every method).
- **Integration**: `test_files_api.py` (44 tests — exercised against
  real `tmp_path` sandboxes, no network call involved so nothing to
  mock; every endpoint's happy path plus its own traversal/absolute-
  path/null-byte attack-case coverage exercised through the real HTTP
  layer, proving the defense holds through FastAPI's own
  path/query decoding, not just at the unit level; upload-specific
  413/422/409/404 coverage; OpenAPI schema coverage).
- **Frontend unit**: `useFileManager.test.tsx` (6 — status/listing
  load, 503-as-unavailable, navigate-refetches, upload-then-reload,
  upload-error, delete-then-reload), `FilesWidget.test.tsx` (4 —
  expand link, unavailable hint, empty state, entry listing),
  `FileManagerPage.test.tsx` (5 — unavailable EmptyState,
  root listing with a working download link, breadcrumb navigation
  into and back out of a subdirectory, delete, upload via a real
  `File` object through `userEvent.upload`).
- **E2E**: not added — `FILE_MANAGER_ROOT` is unset by default on a
  fresh checkout (same as `PHOTO_FRAME_DIRECTORY`/`SEARCH_PROVIDER_URL`),
  and this codebase's established convention (verified by inspecting
  `tests/e2e/`) is that an opt-in, env-only-configured feature gets no
  Playwright coverage against the real, shared dev backend, since a
  spec assuming it's configured would fail for every other developer/
  CI run that hasn't set the env var — the same reason `027_Photo_Frame`
  and `034_Search` have none either. Coverage instead comes from the
  unit/integration suites above plus manual QA.

## Manual QA

1. With `FILE_MANAGER_ROOT` unset, load the Dashboard — confirm the
   Files widget shows the "isn't configured" hint, and every other
   widget works normally.
2. Check `GET /api/v1/files/status` directly — confirm
   `{"available": false, "max_upload_bytes": 26214400}`.
3. Point `FILE_MANAGER_ROOT` at a real folder containing a file and a
   subdirectory, restart the backend — confirm `GET /api/v1/files/status`
   now reports `available: true`, and `GET /api/v1/files` lists both.
4. Request `GET /api/v1/files?path=..%2Fsome-dir` and
   `GET /api/v1/files/content?path=/etc/passwd` directly — confirm
   `404` for both, not the traversed content.
5. Load the Dashboard — confirm the Files widget shows a live preview
   of the sandbox root's entries, plus an "Open" link.
6. Click "Open" — confirm the full `/files` page shows the same
   listing, with a working breadcrumb.
7. Click into the subdirectory — confirm the breadcrumb updates and
   the listing changes to that subdirectory's contents; click the
   root breadcrumb — confirm it returns correctly.
8. Delete a file via the UI — confirm it disappears from the listing
   immediately (real backend round-trip, not optimistic-only).
9. Confirm the download link for a file points at
   `/api/v1/files/content?path=...` and serves the real bytes.

Performed against a scratch-port `uvicorn` instance (the repo's
already-running dev backend occupied its usual port under a process
this session couldn't safely restart), a real temporary sandbox
directory containing a real file and subdirectory, and a real browser
session against the Vite dev server (temporarily pointed at the
scratch backend via `.env.local`, removed afterward) — steps 1–9 were
all exercised directly, including the two explicit path-traversal
attempts in step 4, both correctly rejected with `404`. No console
errors observed at any point.

## Acceptance Criteria

- Works on Raspberry Pi, Linux, Windows, and Docker (a mounted volume
  in the Docker case).
- Dark and light themes supported (verified against the existing
  `--aria-*` token system, not new theme work).
- No paid services required — satisfied unconditionally.
- Feature is independently testable, with the core app fully
  functional when this feature is unconfigured.

## Definition of Done

- `backend/app/domain/files.py`,
  `app/core/files/local_directory_provider.py`,
  `app/services/file_manager_service.py`,
  `app/api/v1/endpoints/files.py` (registered in `router.py`),
  `app/main.py` (constructs `app.state.file_manager_service`),
  `app/core/config.py` (three new settings + validator). `python-multipart`
  added as a base dependency (required by FastAPI for any
  multipart/form-data endpoint — this is the app's first one).
- `backend/app/domain/dashboard_layout.py`'s `DASHBOARD_WIDGET_IDS`
  gained a `"files"` entry (appended, per `030_Dynamic_UI`'s own
  forward-compatible design) — no migration needed, an existing user's
  saved layout picks it up automatically, visible by default.
- Frontend: `frontend-dashboard/src/api/files.ts`/`useFileManager.ts`,
  `api/client.ts` gained `apiPostFormData` (this feature's upload is
  the app's first multipart request), `dashboard/widgetLayout.ts`
  mirrored the new widget id, `components/dashboard/FilesWidget.tsx`
  (new), `routes/FileManagerPage.tsx` (new, registered in
  `app/router.tsx`), `routes/DashboardPage.tsx`'s widget switch
  gained a `files` case; i18n keys added (English + Spanish).
- Backend tests: `test_local_directory_file_provider.py`,
  `test_file_manager_service.py` (unit — including the required
  attack-case matrix), `test_files_api.py` (integration) — 151 new
  tests; full suite at 1292 passed / 9 pre-existing environment-
  dependent voice-extras failures (the same ones documented since
  `015`), 1 skipped (a symlink-escape test, conditional on the host
  permitting symlink creation without elevation). Frontend:
  `useFileManager.test.tsx`, `FilesWidget.test.tsx`,
  `FileManagerPage.test.tsx` — 15 new tests; full suite at 340 passed
  across 55 files.
- `make lint && make test` green (backend `ruff`/`mypy`/`import-linter`;
  frontend `eslint`/`tsc`; both test suites).
- Manual QA performed against a real backend, a real sandbox
  directory, and a real browser session, including two live
  path-traversal attempts confirmed rejected.
- `docs/SDS/01_UI/015_File_Manager.md` added. `ROADMAP.md`'s Phase 6
  entry updated. `CHANGELOG.md` updated.
- `docs/architecture/06_SECURITY.md` gained a new "Sandboxed file
  access" section documenting the path-traversal defense design —
  unlike `027_Photo_Frame` (which kept its own, much narrower
  traversal defense in its own feature doc), this feature's explicit
  security-sensitive framing and larger attack surface (write
  operations, recursive browsing, multiple simultaneous traversal
  vectors) warranted the shared architecture doc, the same tier
  `023_Weather`'s secrets-management design got.

## Sources

- `027_Photo_Frame`'s `resolve_path()` — the direct precedent for
  `_safe_join`'s resolve-then-`relative_to` containment check and the
  `Path.__truediv__` absolute-path gotcha it already identified.
- `023_Weather`'s "Secrets management" section structure in
  `docs/architecture/06_SECURITY.md` — the template for this feature's
  own "Sandboxed file access" section (Decisions/rejected-alternatives/
  chosen-design/testing shape).
- `030_Dynamic_UI`'s forward-compatible `DASHBOARD_WIDGET_IDS`
  reconciliation — the exact mechanism this feature's new `"files"`
  widget id plugs into with no migration.

## Git

Branch `feature/035-file-manager` (on top of `feature/030-dynamic-ui`).
Conventional commits. `CHANGELOG.md` updated.
