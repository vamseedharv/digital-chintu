# 036 Backup Restore

## Status: Done

Full-instance backup/restore — export the live database, every file
under `035_File_Manager`'s sandbox, and a manifest into a single zip
archive; import one back, replacing live state only after the entire
archive has been validated. Opens Phase 9 (Operations & Release).
Triggered from the admin panel (`048_Admin_Panel`), gated by the same
`require_admin_session` auth the rest of that panel already uses.

## Precondition check

The brief's own precondition: "the DB schema (Alembic, from Phase 4
onward) should be reasonably stable — inventory every persisted data
source (DB, uploaded files from 035, settings) before designing the
backup format." Confirmed and inventoried:

**Persisted data sources as of this feature:**

| Source | Table/path | Notes |
|---|---|---|
| SQLite database | `settings.database_url` (default `sqlite:///./data/chintu.db`) | 10 real tables: `settings`, `context_facts`, `reminders`, `alarms`, `todos`, `shopping_items`, `notes`, `secrets`, `notifications`, `push_devices` (migrations `0001`–`0010`), plus Alembic's own `alembic_version`. |
| File manager sandbox | `settings.file_manager_root` (`035_File_Manager`, env-only, unset by default) | App-owned uploads under a single sandboxed root. |

**Explicitly excluded, with reasoning:**

- **`secret_encryption_key`** — an env-only credential (`app/core/config.py`).
  The `secrets` table's ciphertext is still included (it's just part of
  the database file), but only decrypts again on a restore target
  configured with the *same* key — a real, documented restore caveat,
  not a bug. Bundling the key alongside the data it decrypts would
  defeat the point of encrypting it at rest in the first place.
- **`photo_frame_directory`** — the operator's own existing photo
  library (`027_Photo_Frame`), not app-managed content this app
  created. Same reasoning `app/core/config.py` already draws between
  `file_manager_root` (app-owned, backed up) and `photo_frame_directory`
  (operator-owned, not backed up).

The schema is stable enough for this purpose: `format_version` (this
feature's own archive-layout version) is independent of `alembic_revision`
(the database's own schema version at backup time, purely informational
— see "Backend Design"), so a future schema change doesn't require a
`format_version` bump on its own.

## Scope decision: admin panel, not a CLI

The brief offered a choice: "CLI or admin-panel (048) trigger." **Decision:
admin panel only, no CLI.** `048_Admin_Panel` already provides the
authenticated surface this operation needs (a backup/restore endpoint is
exactly the kind of destructive, privileged action that panel exists to
gate), and a CLI would need its own separate credential/access story for
a self-hosted deployment (SSH access, or a `docker exec`) that most
self-hosters already have to reach the admin panel's password anyway. A
CLI can be added later without changing `BackupService`'s own contract
— it's a plain Python class with no FastAPI coupling, callable from
anywhere.

## Backup format: a single versioned zip archive

```
digital-chintu-backup-<timestamp>.zip
├── manifest.json       # format_version, created_at, app_version,
│                        # alembic_revision, table_counts, file_count
├── database.sqlite      # full snapshot of the live database
└── files/                # mirrors file_manager_root's tree, omitted
    └── <relative path>   # entirely when file_manager_root is unset
```

`BACKUP_FORMAT_VERSION` (`app/domain/backup.py`, currently `1`) tracks
the *archive's own layout* — manifest shape, member names — and is
checked for exact equality on restore (`UnsupportedBackupFormat` if it
doesn't match), not range-checked, since only one version exists yet. A
future format change bumps this and adds a migration path in
`BackupService.restore_backup`, not a silent reinterpretation. This is
deliberately a *different* axis from `alembic_revision`, which is the
restored database's own Alembic head at backup time — purely
informational/diagnostic (surfaced in the manifest response, never
enforced against the running app's expected head), so a restore
followed by a stale schema is a visible, explainable state ("run
`alembic upgrade head`"), not a silent surprise.

## Why SQLite's own online backup API, not a raw file copy

`sqlite3.Connection.backup()` is used in both directions —
`create_backup()`'s snapshot and `restore_backup()`'s final write —
instead of `shutil.copy()`. A raw copy risks a torn/inconsistent read if
a write is in progress against the live file mid-copy (this app's own
SQLAlchemy engine may have an open connection at the moment a backup is
requested); the online backup API is SQLite's own mechanism for taking a
consistent snapshot of a database another connection has open.

## Restore safety: validate everything before touching live state

`BackupService.restore_backup()` reads and validates the *entire*
archive — manifest, database file, file-manager tree — into a temporary
directory first. Nothing about the running app's own database file or
file-manager sandbox is touched until every check has passed:

1. Archive is a valid zip.
2. `manifest.json` exists, parses, and has a supported `format_version`.
3. `database.sqlite` exists and looks like a genuine Digital Chintu
   database (`SELECT name FROM sqlite_master WHERE type='table' AND
   name='settings'` succeeds).
4. Every `files/` member's path resolves *inside* the extraction
   directory — a zip-slip check (`resolved_target.relative_to(resolved_dest)`,
   raising on a `../`-escaping or absolute member path), the same
   containment check `app/core/files/local_directory_provider.py`'s own
   `_safe_join` already established for ordinary API requests.

Only after all four pass does `restore_backup()` dispose the SQLAlchemy
engine's connection pool (releasing any open handle to the live database
file — necessary on Windows, where an open file can't be overwritten),
copy the validated database into the live path, dispose the pool again,
and — only if `file_manager_root` is configured — replace its contents
with the archive's `files/` tree. A malformed or corrupt archive
therefore fails cleanly (`InvalidBackupArchive`/`UnsupportedBackupFormat`,
both subclasses of `RestoreError`), leaving the live instance exactly as
it was; verified by a dedicated test
(`test_a_failed_restore_leaves_the_live_database_untouched`).

## A critical test-isolation gap found and fixed

`BackupService` reads `settings.database_url` and
`settings.file_manager_root` **directly**, via raw `sqlite3` connections
— by necessity, since a restore has to touch the literal live database
file, not go through an ORM session. This means it completely bypasses
the `get_db` FastAPI dependency that `tests/conftest.py`'s
`make_test_client()` overrides for test isolation — that override only
affects `Depends(get_db)`-based access, which `BackupService` never
uses.

While manually smoke-testing the real `/admin/backup`/`/admin/backup/restore`
endpoints through `make_test_client(create_app())` (believing it gave
the same isolation every other test in this repo relies on), this was
discovered the hard way: the smoke test actually read from and briefly
wrote to the real developer database (`backend/data/chintu.db`) and the
real `FILE_MANAGER_ROOT`, not an isolated one — confirmed by direct
`sqlite3` inspection immediately after (all 11 tables intact, the one
pre-existing `reminders` row still present, `data/files/` unchanged;
harmless in this instance only because the round trip restored the
exact same data it had just backed up).

This directly violates `make_test_client()`'s own documented guarantee
("tests can never read or write the developer's real
backend/data/chintu.db"). Fixed at the source, not per-test: **`make_test_client()`
now also swaps `app.state.backup_service` for a `BackupService` pointed
at a fresh `tempfile.mkdtemp()`-backed SQLite file and files directory**,
the same blanket protection its existing `get_db` override already
gives every other feature. Every test that needs to exercise real
backup/restore behavior against seeded data (unit or integration) still
installs its own dedicated, `tmp_path`-scoped `BackupService` instance
— mirroring `test_admin_api.py`'s existing `_install_admin_auth`
pattern — but a test that merely happens to touch these endpoints
incidentally, or forgets to install one, can no longer silently corrupt
real developer data. This is the single most important thing to
remember when extending this feature's tests, or any future feature
whose service reads `DATABASE_URL`/`FILE_MANAGER_ROOT` directly instead
of through `get_db`.

## Non-goals

- **No CLI trigger.** See "Scope decision" above.
- **No incremental/differential backups.** Every backup is a full
  snapshot — simplicity over efficiency, appropriate for a Pi-class
  self-hosted database this size; revisit only if real deployments show
  this doesn't scale.
- **No scheduled/automatic backups.** A manual, on-demand action from
  the admin panel — a scheduler-driven recurring backup is a reasonable
  future extension of the same `BackupService`, but wasn't asked for and
  isn't built here.
- **No cloud/remote storage upload.** The archive downloads to the
  operator's own browser; where they store it afterward is their
  choice, consistent with "no paid backup service" and this app's
  broader "no paid services required" constraint.
- **No cross-database-engine restore.** Both create and restore assume
  SQLite (`sqlite_db_path()` returns `None` and both operations refuse
  to proceed for any other `DATABASE_URL` scheme) — the only engine this
  app supports today (see `docs/architecture/03_DATABASE_DESIGN.md`).
- **CI/CD**: still open, correctly deferred to `050_Release_v1` — see
  "CI/CD precondition note" below.

## Non-functional Requirements

- Cross platform: pure-stdlib (`sqlite3`, `zipfile`, `tempfile`,
  `shutil`) — no new dependency.
- No paid services: the archive is a local file the browser downloads;
  no third-party backup service involved.
- Optional/disableable: not gated behind a Setting — always available
  whenever the admin panel itself is (i.e. whenever `ADMIN_PASSWORD` is
  configured), since a SQLite database always exists for a running
  instance (unlike, say, `file_manager_service`, which has a genuine
  "unconfigured" state). `file_manager_root` being unset just means the
  archive's `files/` section (and a restore's file replacement) is
  skipped — proven by dedicated tests.
- Must not break previously implemented features — verified: full
  backend suite green except the pre-existing, unrelated voice/audio
  environment baseline (see "Testing"); full frontend suite green.

## Backend Design

- `app/domain/backup.py` — `BackupManifest` (frozen dataclass),
  `BACKUP_FORMAT_VERSION`, and the exception hierarchy
  (`BackupError`; `RestoreError` → `UnsupportedBackupFormat`,
  `InvalidBackupArchive`). No zipfile/sqlite3/FastAPI coupling — pure
  domain concepts, per this app's own layering convention.
- `app/services/backup_service.py` — `BackupService.create_backup()`/
  `restore_backup()`. See "Backup format", "Why SQLite's own online
  backup API", and "Restore safety" above for the design; `dispose_engine`
  is injected as a callable (`engine.dispose` in production) rather than
  imported directly, so tests can swap it for a no-op.
- `app/db/session.py` — `sqlite_db_path(database_url: str) -> Path |
  None` extracted as a new **public** function (previously inline/private
  logic), shared between this module's own directory-creation code and
  `BackupService`, which needs the identical live-database-path
  resolution.
- `app/core/config.py` — `backup_max_archive_bytes` (default 500 MiB),
  an infra-level knob mirroring `file_manager_max_upload_bytes`'s own
  tier, sized larger since a backup bundles the whole database plus
  every file, not one upload.
- `app/main.py` — `app.state.backup_service` constructed once in
  `create_app()`, always (no "unconfigured" state, unlike
  `file_manager_service` — a SQLite database always exists for a
  running instance).
- `app/api/v1/endpoints/admin.py` — `GET /admin/backup`,
  `POST /admin/backup/restore`, both behind `Depends(require_admin_session)`;
  translates `BackupError`/`InvalidBackupArchive`/`RestoreError` to HTTP
  status codes (500/422/500 respectively) and enforces
  `backup_max_archive_bytes` via the same fixed-chunk-size `_read_capped`
  pattern `app/api/v1/endpoints/files.py`'s own upload endpoint already
  established (never trusting the client-sent `Content-Length`).

## Database

No new table, no schema change. `BackupService` reads/writes the
existing SQLite file directly (via `sqlite3`, not the ORM) — see
"Backend Design".

## APIs

- `GET /api/v1/admin/backup` — returns the archive as
  `application/zip` with a `Content-Disposition: attachment` header
  (`digital-chintu-backup-<timestamp>.zip`). 500 on `BackupError` (e.g.
  no database file found — shouldn't happen in practice, but handled).
- `POST /api/v1/admin/backup/restore` — `multipart/form-data`, field
  `archive`. Returns `{"manifest": {...}, "restored_at": "..."}` on
  success. 413 if the upload exceeds `backup_max_archive_bytes`, 422 for
  `InvalidBackupArchive`/`UnsupportedBackupFormat`, 500 for any other
  `RestoreError`.

Both require an admin session (cookie or bearer token, same as every
other `/admin/*` route since `038_Mobile_API`).

## WebSocket Events

None — a request/response operation, not a long-running or streamed
one.

## Configuration

- `BACKUP_MAX_ARCHIVE_BYTES` (env-only, default `524288000` / 500 MiB) —
  `app/core/config.py`'s `backup_max_archive_bytes`.

## Frontend Design

- `frontend-dashboard/src/api/admin.ts` — `downloadBackup(): Promise<Blob>`
  (raw `fetch`, not `adminFetch`, since the response body is a zip, not
  JSON) and `restoreBackup(file: File): Promise<BackupRestoreResponse>`
  (multipart `FormData`, no `Content-Type` header so the browser sets its
  own boundary — the same reasoning `apiPostFormData` in `api/client.ts`
  already established for `035`'s own upload).
- `frontend-dashboard/src/routes/AdminPage.tsx` — a new
  `BackupRestoreSection`, alongside `OverviewSection`/`PluginsSection`:
  a "Download backup" button (triggers the download via a
  `URL.createObjectURL` + programmatic `<a>` click, then revokes the
  object URL) and a file input for restore, gated by
  `window.confirm()` before calling the endpoint — **this app's one
  deliberate use of `window.confirm()`**, justified given restore's
  irreversible, whole-instance-replacing nature (no existing lighter-weight
  confirmation pattern in this codebase fit a destructive action this
  significant). Shows the restored table count on success.
- i18n keys added under `admin.backup.*` (English canonical + Spanish,
  per `032_Multilingual`'s compile-time-checked dictionary).

## Testing

- **Unit** (`backend/tests/unit/test_backup_service.py`, 16 new) —
  `BackupService` exercised directly against `tmp_path`-backed SQLite
  files and file directories (never the real `DATABASE_URL`): archive
  contents/manifest correctness (format version, alembic revision, table
  counts, file count), behavior with `file_manager_root` unset, missing
  database file, missing `alembic_version` table, a full round trip
  (backup → mutate live state → restore → verify original state, plus
  `dispose_engine` called exactly twice), restore without a configured
  file manager root, and every validation-failure path (non-zip payload,
  missing manifest, malformed JSON, unsupported format version, missing
  database file, a database without a `settings` table, a corrupt
  database file, a zip-slip file member path, and confirming a failed
  restore leaves the live database byte-for-byte unchanged).
- **Integration** (`backend/tests/integration/test_admin_backup_api.py`,
  8 new) — through the real, fully-mounted admin router: 401 without a
  session for both endpoints, a real `GET /admin/backup` returning a
  genuine zip with the correct headers, 500 when no database file
  exists, a full round trip through the real HTTP API (download →
  mutate → upload → verify restored state, exactly mirroring the unit
  test but via `TestClient`), 422 for a non-zip upload, 413 for an
  oversized upload, and an OpenAPI-schema smoke check. **Every test in
  this file installs its own isolated `BackupService` via
  `_install_backup_service(client, tmp_path)`** — see "A critical
  test-isolation gap found and fixed" above for why this matters more
  here than for any other feature's tests.
- **Frontend** (`AdminPage.test.tsx`, 5 new, nested under a `describe('backup
  & restore')` block) — download button triggers the request with
  `credentials: 'include'`, a download failure shows the error message,
  restoring asks for confirmation and reports the restored table count,
  cancelling the confirmation dialog skips the request entirely, and a
  restore failure shows its own error message. `window.confirm` is
  mocked via `vi.spyOn`; file selection uses
  `@testing-library/user-event`'s `upload()`.
- Full backend suite: 1497 passed, 1 skipped (environment-specific,
  pre-existing), 9 failed — all 9 are the pre-existing, unrelated
  voice/audio-dependency baseline (`test_conversation_api.py`,
  `test_stt_api.py`, `test_tts_api.py`, `test_wake_word_api.py`,
  `test_stt_runtime.py`, `test_tts_runtime.py`, `test_voice_runtime.py`),
  confirmed identical with and without this feature's changes applied
  (this dev environment has the optional voice extras installed, so the
  "degrades gracefully when missing" tests exercise real hardware paths
  instead of the fail-soft path they assert). Full frontend suite: 377
  passed, 0 failed.

## Manual QA

Performed against the repo's real dev backend and dashboard:

1. Logged into `/admin` with the real `ADMIN_PASSWORD`. The new "Backup
   & restore" section renders correctly (description text, "Download
   backup" button, "Restore from backup file" input).
2. Clicked "Download backup" — a real `GET /api/v1/admin/backup` request
   returned `200 OK`; confirmed via the browser's own network log. This
   is a read-only operation (`create_backup()` only ever reads the live
   database via SQLite's online backup API into a temp snapshot), so it
   was safe to exercise against the real dev database directly.
   Re-verified afterward via direct `sqlite3` inspection that the real
   `data/chintu.db` was unaffected (`reminders` row count unchanged).
3. The restore path's UI wiring (confirmation dialog, file upload,
   success/error rendering) and its actual round-trip behavior
   (download → mutate → restore → verify) are both already covered
   end-to-end by the automated test suites above; the Browser-pane tool
   used for this session's manual QA has no file-upload capability, so a
   live restore against the real dev database wasn't attempted from the
   browser — deliberately, given the "measure twice, cut once" standard
   this feature's own test-isolation incident (see above) already
   underscored for anything that can overwrite real developer data.

## CI/CD precondition note

Per the brief's own note: confirmed via `docs/features/003_CI_CD.md`
and `docs/guides/Release_Process.md` that CD (deployment automation,
image publishing) still does not exist — `003_CI_CD` delivered CI only
— and `Release_Process.md` remains a stub. Both are correctly deferred
to `050_Release_v1`, the phase's own natural place to finalize them; not
implemented as part of this feature.

## Acceptance Criteria

- Works on Raspberry Pi, Linux, Windows, and Docker — pure stdlib,
  same SQLite file this app already requires everywhere.
- Dark and light themes: unaffected — the new section reuses existing
  `Card`/`Button`/`Heading`/`Text` components, same as the rest of the
  admin panel.
- No paid services required — satisfied unconditionally.
- Feature is independently testable, and **opens Phase 9** (Operations &
  Release) — `036_Backup_Restore` is Done; `037_User_Profiles`,
  `043_Logging`, `044_Monitoring`, `045_Performance`, `046_Offline_Mode`,
  `047_Update_Manager`, `049_Documentation`, `050_Release_v1` remain.

## Definition of Done

- `backend/app/domain/backup.py`, `backend/app/services/backup_service.py`,
  `backend/app/db/session.py` (`sqlite_db_path` extraction),
  `backend/app/core/config.py` (`backup_max_archive_bytes`),
  `backend/app/main.py` (`app.state.backup_service` wiring),
  `backend/app/api/v1/endpoints/admin.py` (two new endpoints).
- `backend/tests/conftest.py` — `make_test_client()` now also isolates
  `app.state.backup_service` (see "A critical test-isolation gap found
  and fixed").
- `frontend-dashboard/src/api/admin.ts` (`downloadBackup`/`restoreBackup`),
  `src/routes/AdminPage.tsx` (`BackupRestoreSection`); i18n keys added
  (English + Spanish).
- Backend tests: 24 new (16 unit + 8 integration). Frontend tests: 5
  new. `make lint && make test` green — `ruff`/`mypy` (backend),
  `eslint`/`tsc` (frontend), both test suites (full breakdown above).
- Manual QA performed against a real backend and browser (see above).
- `docs/SDS/09_Operations/093_Backup.md` created. `ROADMAP.md`'s Phase 9
  entry updated — **opens Phase 9**. `CHANGELOG.md` updated.

## Sources

- `035_File_Manager`'s `_safe_join` — the direct precedent this
  feature's own zip-slip check (`_safe_extract_files`) follows.
- `048_Admin_Panel`'s `require_admin_session`/`_read_capped` — the
  direct precedent for this feature's auth gate and capped-upload
  reading.
- `tests/conftest.py`'s own `make_test_client()` docstring — the
  existing guarantee this feature's own test-isolation incident
  revealed as silently broken, and which this feature's fix restores.

## Git

Branch `feature/036-backup-restore`. Conventional commits.
`CHANGELOG.md` updated.
