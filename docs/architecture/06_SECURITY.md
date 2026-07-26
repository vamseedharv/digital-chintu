# 06 Security

Status: baseline decisions made during Project Setup; no auth/secrets-management
feature exists yet (nothing today requires a user account or API key).

## Decisions made so far

- **`debug` defaults to `False`** (`backend/app/core/config.py`). An
  unconfigured deployment (no `.env` present) will not leak verbose FastAPI
  tracebacks. Local dev opts into `DEBUG=true` explicitly via
  `backend/.env.example`.
- **`debug=true` is a hard validation error when `app_env=production`** —
  not just a default someone could still override into an unsafe
  combination. `Settings` raises at construction time (app fails to start)
  rather than serving verbose tracebacks in a deployment that declared
  itself production.
- **CORS is an explicit allow-list**, never a wildcard
  (`CORS_ORIGINS`, comma-separated). Verified by an integration test that
  asserts an unconfigured origin does *not* get an
  `Access-Control-Allow-Origin` header back.
- **Docker images run as non-root**: `backend`'s image creates and switches
  to a `chintu` user before serving traffic; only build steps run as root.
- **No secrets are committed**: `.gitignore` excludes `.env`/`.env.*`
  (keeping `!.env.example`), and every `.env.example` contains only
  non-sensitive defaults.
- **`.dockerignore`** on both services keeps `.env`, `.venv`, and
  `node_modules` out of the build context (defense in depth — even though
  `.env` was never expected there, an explicit exclusion is cheap insurance).
- **Fixed Docker resource limits** (`mem_limit: 512m`/`128m`, `cpus: 1.0`/`0.5`
  in `docker-compose.yml`) bound each container's worst-case resource
  consumption — basic availability protection on a shared, resource-constrained
  device (Raspberry Pi). Memory limits confirmed enforced via `docker inspect`;
  CPU limits are valid config but weren't enforced on the Docker Engine
  version tested (see [BACKLOG.md](../../BACKLOG.md)).
- **Context Memory (`033_Context_Memory`) applies data minimization to the
  first feature that durably persists learned information about the
  household.** Stored values are bounded (`value` ≤1000 chars, `source`
  ≤64 chars) — this store is for small, explicit, named facts a caller
  deliberately decides are worth keeping long-term, never a bulk copy of
  `016_Session_Memory`'s raw conversation turns; nothing gets persisted
  just because it was said, only what a feature explicitly `remember()`s.
  `GET /api/v1/context` (list everything stored) and
  `DELETE /api/v1/context`/`DELETE /api/v1/context/{key}` (forget
  everything / forget one fact) exist specifically so nothing is retained
  that can't be inspected or erased through the same API that wrote it.
  This does **not** add authentication or per-user scoping — same
  household-wide, no-per-user-scoping limitation already accepted for
  Settings (see "Not implemented yet" below) — so anyone with API access
  can currently read or erase it, an accepted limitation until real auth/
  `037_User_Profiles` exists, not one this feature could fix on its own.

- **Google Calendar integration (`022_Google_Calendar`) deliberately
  avoids OAuth, so it does not trigger the "secrets-management story
  before Phase 5" item below.** This was flagged as the first feature
  needing OAuth against a third-party provider; rather than solving
  secrets management ad hoc or pulling that decision forward, the feature
  scoped itself to Google Calendar's own read-only "secret address in
  iCal format" feed — a plain HTTPS URL with no OAuth client, no access/
  refresh token, and no sign-in flow inside this app. It's stored as a
  regular DB-overridable Setting (`google_calendar_ics_url`, reusing
  `008_Settings`'s mechanism), which is a reasonable fit for this
  specific credential shape — read-only, user-revocable by regenerating
  the URL in Google's own UI, scoped to exactly one calendar — but is
  **not** a general secrets-management solution. The "before Phase 5"
  item in `BACKLOG.md` remains open: whichever Phase 5 integration first
  needs a real OAuth access/refresh token pair (`025_Spotify` is the
  likely candidate) still needs this decided from scratch.

## Not implemented yet

- No authentication/authorization on any endpoint — everything under
  `/api/v1` is unauthenticated. Add this before any feature exposes
  sensitive data or write operations.
- No rate limiting, no HTTPS termination (expected to be handled by
  whatever reverse proxy sits in front of this in a real deployment — not
  yet documented here since no deployment guide beyond Docker Compose exists).
- No dependency-vulnerability scanning wired into CI yet (see [BACKLOG.md](../../BACKLOG.md)).

Revisit this document as soon as the first feature introduces user accounts,
API tokens, or handles data that needs encryption at rest.
