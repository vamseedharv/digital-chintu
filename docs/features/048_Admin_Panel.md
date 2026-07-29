# 048 Admin Panel

## Status: Done

An operator-only admin view — system health/feature status, plugin
listing, and clearly-marked extension points for user/profile
management and logs once those features exist — gated by a minimal,
single-shared-credential auth mechanism. **Flagged security-sensitive
by the brief**: this is the first feature in the app that requires any
authentication at all. Fourth and final Phase 6 (UI Depth) feature,
after `029_Notifications`/`030_Dynamic_UI`/`035_File_Manager` — **this
closes Phase 6.**

## Precondition check

The brief's own precondition: `docs/architecture/06_SECURITY.md`
documents that every `/api/v1` endpoint is unauthenticated today, and
`BACKLOG.md`'s open security item explicitly warns "add this before
any feature exposes sensitive data or write operations" — an admin
panel is exactly such a surface. The brief asked me to scope this
feature to include *at minimum* admin-surface auth, and to flag to the
user whether repo-wide auth should be tackled instead. **I raised this
explicitly before writing any code** (via a direct clarifying
question, since this is an architecture-scope decision the brief
itself said was the user's to make, not mine to assume) and the user
confirmed: ship a minimal, admin-surface-only gate now; defer
repo-wide, multi-user authentication to `037_User_Profiles` (Phase 9,
not started) as its own feature. See "Auth scope decision" below for
the full reasoning this confirms.

## Auth scope decision

### Chosen: a single shared admin credential, gating only `/api/v1/admin/*`

- **One password, one role.** `ADMIN_PASSWORD` (env-only, never
  DB-overridable — see "why env-only" below) is the entire credential
  model. There is no concept of multiple admin accounts, usernames, or
  permission levels — anyone who knows the password is "the admin."
  This matches the household-wide, no-per-user-scoping limitation
  every other stateful feature in this app already accepts (Settings,
  Context Memory) rather than inventing a half-built multi-user system
  for one feature.
- **Sessions are in-memory, sliding-expiry, single-process.**
  `AdminAuthService` (mirrors `016_Session_Memory`'s own
  `SessionMemoryService` shape exactly — injectable clock, lazy
  eviction, no scheduled sweep job) issues an opaque
  `secrets.token_urlsafe(32)` session id on successful login, stored
  as an `HttpOnly`, `SameSite=Lax` cookie scoped to the `/api/v1/admin`
  path only. A backend restart clears every session, requiring the
  password again — expected, accepted behavior, not a gap, the same
  posture `016`'s own in-memory design already established.
- **Every other `/api/v1` endpoint remains exactly as unauthenticated
  as it was before this feature** — this was a deliberate scope
  boundary, not an oversight. `require_admin_session`
  (`app/api/v1/deps.py`) is applied to precisely one route,
  `GET /api/v1/admin/overview`; nothing else in the router changed.

### Why not repo-wide authentication now

Considered and explicitly rejected for this feature, per the user's
own confirmed choice:

- **Scope**: repo-wide auth would touch every existing endpoint's
  tests, every frontend API call, and the onboarding flow — a much
  larger surface than "build an admin panel," and squarely inside
  `037_User_Profiles`'s own planned scope (Phase 9). Pulling that
  forward here would be exactly the kind of "implement future
  features" the brief explicitly prohibits.
- **No user model exists yet.** Real multi-user auth needs accounts,
  roles, and a durable credential store — none of which this app has.
  Building a throwaway version of that just for the admin panel would
  likely need to be redesigned, not reused, once `037` actually adds
  real user accounts.
- **The admin surface is genuinely separable.** Nothing about
  protecting `/api/v1/admin/*` required touching any other endpoint,
  so scoping the gate to exactly the new sensitive surface satisfies
  the brief's "at minimum" bar without over-building.

### Why env-only, not a DB-backed Setting

Same reasoning `SECRET_ENCRYPTION_KEY` already established in
`docs/architecture/06_SECURITY.md`'s "Secrets management" section: the
credential that gates access to a surface can't itself live somewhere
that surface (or a compromise of the underlying DB) could read or
change. `ADMIN_PASSWORD` unset (the default) means the admin panel is
entirely disabled — `GET /api/v1/admin/auth/status` reports
`available: false`, every other `/admin/*` route fails soft
(`503`/`401`).

### Why a session cookie, not a bearer token / JWT

A signed session cookie needs no new dependency (no JWT library) and
lets the browser handle credential storage/attachment automatically —
appropriate for a browser-only admin UI with no separate API client to
support yet. `secure` on the cookie follows the same `app_env`
signal `debug`'s own cross-field validator already uses: `True` only
when `APP_ENV=production` (assumed to mean the deployment is reachable
over HTTPS, directly or via a reverse proxy), `False` in
development/testing so a plain-HTTP LAN deployment (the common
Raspberry Pi case) doesn't silently lose the cookie.

## Scope

- `AdminAuthService` (`app/services/admin_auth_service.py`) — login/
  logout/validate, in-memory sliding-expiry sessions.
- `GET /api/v1/admin/auth/status`, `POST /api/v1/admin/auth/login`,
  `POST /api/v1/admin/auth/logout`, `GET /api/v1/admin/overview`
  (protected).
- A real admin UI at `/admin` (login form when unauthenticated,
  otherwise: System overview, Plugins, and two clearly-marked
  extension-point sections for Users and Logs).
- Unit + integration tests, **including a dedicated auth-bypass
  attempt suite**: no cookie, a forged/garbage cookie, a session id
  genuinely issued by a *different* `AdminAuthService` instance
  (simulating a pre-restart session), and calling the protected route
  when the admin panel isn't configured at all — all rejected with
  `401`.

## Extension points (deliberately not built)

- **Plugin management** (`010_Plugin_Framework`): `010` itself is
  done, but no real plugin has ever been dropped into `plugins/`.
  Rather than invent a plugin just to prove management UI, the admin
  panel's "Plugins" section reuses the existing, pre-existing-and-
  already-public `GET /api/v1/plugins` (`app/api/v1/endpoints/plugins.py`)
  directly — real data, honestly empty today, populated automatically
  once a real plugin exists. No enable/disable *action* exists in this
  version either, since `010`'s own design makes that an env-only
  (`ENABLED_PLUGINS`) deployment-time decision, not a runtime API — see
  `docs/architecture/05_PLUGIN_SDK.md`'s "Enabling / disabling".
- **User/profile management** (`037_User_Profiles`, Phase 9, not
  started): the admin UI's "Users" section is a real, clearly-labeled
  card explaining what's coming and that it isn't available yet — no
  backend call behind it at all, deliberately, since there's no user
  model to call into yet.
- **Logs** (`043_Logging`, Phase 9, not started): same treatment as
  Users — a real, labeled placeholder section, no backend call.

Both placeholders are literal UI, not a TODO comment — an operator
opening `/admin` today sees exactly what exists and what's coming,
rather than a missing tile or a broken link.

## Non-functional Requirements

- Cross platform: no new native dependency (`secrets`/`hmac` are
  Python stdlib).
- No paid services — a local credential/session mechanism only.
- Fails soft: unconfigured, wrong password, missing/forged/expired
  session, and a genuinely-down status check each resolve to a
  distinct, correctly-handled state (`503`/`401`/friendly UI copy),
  never an unhandled exception.
- **Auth-bypass resistance is the primary non-functional requirement**
  — see "Security design" below.

## Security design

### Constant-time password comparison

`AdminAuthService.login` compares the supplied password via
`hmac.compare_digest`, not `==` — a naive equality check leaks the
number of matching leading characters through response timing,
letting an attacker recover the password one character at a time
across many requests. `compare_digest` runs in time independent of
where the strings first differ.

### Session ids are unguessable, not sequential

`secrets.token_urlsafe(32)` (32 bytes = 256 bits of entropy from a
CSPRNG) — not an incrementing counter or a predictable hash, so a
valid session id can't be brute-forced or guessed from another one.

### Indistinguishable failure modes

`require_admin_session` returns the identical `401` for a missing
cookie, an unknown session id, an expired one, and (implicitly, since
`validate()` never raises) even when the admin panel isn't configured
at all — nothing about *why* access was denied leaks to an
unauthenticated caller. This mirrors `035_File_Manager`'s own
"a traversal attempt and an unknown path get the identical 404"
principle, applied to auth instead of path containment.

### Cookie scope and flags

`HttpOnly` (unreadable from JavaScript, defeating a same-origin XSS
attempt to exfiltrate it), `SameSite=Lax` (blocks the cookie being
attached to most cross-site requests, a lightweight CSRF mitigation
without needing a separate token scheme), and `path=/api/v1/admin`
(the cookie is never sent to any other route in the app, shrinking
where it can leak or be replayed from).

### What this explicitly does not defend against

Documented honestly, not silently: no rate limiting on login attempts
(a determined attacker with network access could brute-force the
password offline-speed — mitigated only by password strength, which
is the operator's responsibility), no account lockout, no audit log of
admin actions. These are accepted limitations for a first version,
consistent with `docs/architecture/06_SECURITY.md`'s existing "Not
implemented yet" section — revisit alongside real rate limiting
(already listed there) rather than solving it narrowly just for this
one login endpoint.

## UI

- Dark mode / light mode: yes — reuses `Card`/`Heading`/`Text`/`Button`/
  `EmptyState`/`VoiceSurface`, no new theme work.
- Accessibility: the login form's password field has a real
  associated `<label>` (visually hidden, not just a placeholder); a
  failed login surfaces via `role="alert"`; the logout button has
  visible text, not a bare icon.
- Discoverability: `/admin` has no Dashboard tile — its only entry
  point is `components/voice/FallbackNav.tsx`'s manual-navigation menu
  (already collapsed behind an icon button by default), the least
  prominent place in the app to put an operator-only surface,
  consistent with this app's "voice is primary, manual nav is
  fallback" design.

## Backend Design

- `app/domain/admin_auth.py`: `AdminSession`, `AdminAuthUnavailable`,
  `InvalidAdminCredentials` — pure contract.
- `app/services/admin_auth_service.py`: `AdminAuthService` — see
  "Auth scope decision" above for the full design.
- `app/api/v1/endpoints/admin.py`: auth endpoints + the protected
  overview endpoint. `_FEATURE_SERVICES` in that module intentionally
  covers only the services that already expose a uniform `.available`
  property (`search`, `photo_frame`, `file_manager`, plus `secrets`
  via `secret_encryptor` presence) — see "Scope decision" below for
  why Weather/Spotify/YouTube/News/Calendar aren't included.
- `app/api/v1/deps.py`: `require_admin_session` — the one new
  dependency, applied to exactly one route.
- `app/main.py`: constructs one `AdminAuthService` at startup, same
  "cheap stateful singleton on `app.state`" pattern every other
  optional feature here already uses.

### Scope decision: which features the overview reports

Weather/Spotify/YouTube/News/Calendar each compute "is this
configured" a different way internally (their own status endpoint's
own logic), not through a single shared `.available` property the way
`SearchService`/`PhotoService`/`FileManagerService`/`SecretsService`
do. Rather than write five bespoke checks (or silently miss five
features), the admin overview's feature list stays to the four
services already shaped consistently — an honest, if partial, "what's
configured" view rather than a complete one. Extending this to cover
every integration is a natural, low-risk follow-up, not attempted here
to avoid scope creep beyond what a first admin overview needs to prove
itself useful.

## Database

None — sessions are in-memory only (see "Auth scope decision").

## APIs

| Method | Path | Body/Cookie | Response | Notes |
|---|---|---|---|---|
| `GET` | `/api/v1/admin/auth/status` | reads session cookie if present | `{"available": bool, "authenticated": bool}` | Never requires auth itself. |
| `POST` | `/api/v1/admin/auth/login` | `{"password": str}` | `{"authenticated": true}`, sets session cookie | `503` unavailable, `401` wrong password. |
| `POST` | `/api/v1/admin/auth/logout` | reads session cookie if present | `204`, clears cookie | Idempotent — succeeds even with no active session. |
| `GET` | `/api/v1/admin/overview` | requires valid session cookie | `{"app_name", "environment", "debug", "features": [...], "plugin_count"}` | `401` for any invalid/missing/forged session. |

The admin UI's "Plugins" section separately calls the pre-existing,
unauthenticated `GET /api/v1/plugins` — see "Extension points" above.

## WebSocket Events

None.

## Configuration

- `ADMIN_PASSWORD` (env-only, unset by default — the admin panel is
  disabled until set).
- `ADMIN_SESSION_TTL_SECONDS` (env-only, default 43200 = 12 hours,
  bounded 60–604800).

## Testing

- **Unit**: `test_admin_auth_service.py` (15 tests — availability,
  login success/wrong-password/unavailable, session-id uniqueness,
  validate for unknown/`None`/never-configured, logout, and a full
  sliding-expiry matrix using an injectable fake clock: expires after
  TTL, survives within the window, validating resets the window,
  independent expiry across sessions).
- **Integration**: `test_admin_api.py` (16 tests — status/login/
  logout happy paths and failure modes, plus the required auth-bypass
  suite: `401` for no cookie, a forged garbage cookie, a session id
  from a genuinely different `AdminAuthService` instance, and calling
  the protected route with any cookie when the panel isn't configured
  at all; a real overview response shape check including a live
  "configure `file_manager` -> overview reflects it as available"
  round trip; OpenAPI schema coverage).
- **Frontend unit**: `AdminAuthProvider.test.tsx` (7 — every status
  outcome including a genuine network-error state, login success/
  failure, logout), `AdminPage.test.tsx` (6 — unavailable EmptyState,
  login form, wrong-password error stays on the form, successful
  login renders the real overview + plugins + both extension-point
  placeholders, already-authenticated-on-load, logout returns to the
  login form).
- **E2E**: not added — `ADMIN_PASSWORD` is unset by default on a
  fresh checkout, same reasoning `035_File_Manager`'s own "Testing"
  section already documents for its own opt-in, env-only-configured
  feature (this codebase's established convention, verified by
  inspecting `tests/e2e/`, is that such features get no Playwright
  coverage against the real, shared dev backend).

## Manual QA

1. With `ADMIN_PASSWORD` unset, open `/admin` — confirm the "isn't
   configured" EmptyState, and that `GET /api/v1/admin/auth/status`
   reports `{"available": false, "authenticated": false}`.
2. Set `ADMIN_PASSWORD`, restart the backend, reload `/admin` — confirm
   the login form appears.
3. Submit the wrong password — confirm a visible error message, still
   on the login form, no session cookie set.
4. Submit the correct password — confirm the shell appears (System
   overview with real app identity/feature list, Plugins list, Users/
   Logs placeholders), and a session cookie is present
   (`HttpOnly`, scoped to `/api/v1/admin`).
5. Reload the page — confirm the session persists (still authenticated,
   no need to log in again) via `GET /api/v1/admin/auth/status`.
6. Click "Log out" — confirm the login form reappears and the session
   cookie is cleared.
7. **Auth-bypass attempts, directly against the API**: call
   `GET /api/v1/admin/overview` with no cookie at all — confirm `401`.
   Call it again with a cookie set to an obviously-forged value
   (`chintu_admin_session=not-a-real-session`) — confirm `401`. Confirm
   neither response reveals anything about whether the admin panel is
   even configured (both look identical to the "unconfigured" case).
8. Confirm every other, pre-existing `/api/v1` endpoint (e.g.
   `GET /api/v1/health`) still works with no authentication at all —
   this feature must not have accidentally gated anything else.

Performed against the repo's real dev backend and a real browser
session. All eight steps confirmed the expected behavior, including
both live bypass attempts in step 7 correctly rejected with `401`.

## Acceptance Criteria

- Works on Raspberry Pi, Linux, Windows, and Docker.
- Dark and light themes supported (verified against the existing
  `--aria-*` token system, not new theme work).
- No paid services required — satisfied unconditionally.
- Feature is independently testable, with the core app fully
  functional (and every pre-existing endpoint still unauthenticated)
  when this feature is unconfigured.

## Definition of Done

- `backend/app/domain/admin_auth.py`,
  `app/services/admin_auth_service.py`,
  `app/api/v1/endpoints/admin.py` (registered in `router.py`),
  `app/api/v1/deps.py` (`require_admin_session`), `app/main.py`
  (constructs `app.state.admin_auth_service`), `app/core/config.py`
  (two new settings + validator).
- Frontend: `frontend-dashboard/src/api/admin.ts`/`api/plugins.ts`,
  `admin/AdminAuthContext.ts`/`AdminAuthProvider.tsx`/
  `useAdminAuthContext.ts` (scoped to the `/admin` route only, not
  mounted at the app root), `routes/AdminPage.tsx` (new, registered in
  `app/router.tsx`), `components/voice/FallbackNav.tsx` gained an
  "Admin" entry; i18n keys added (English + Spanish).
- Backend tests: `test_admin_auth_service.py` (unit),
  `test_admin_api.py` (integration, including the required auth-bypass
  suite) — 31 new tests; full suite at 1323 passed / 9 pre-existing
  environment-dependent voice-extras failures (the same ones
  documented since `015`), 1 skipped (035's own conditional
  symlink-privilege test, unrelated to this feature). Frontend:
  `AdminAuthProvider.test.tsx`, `AdminPage.test.tsx` — 13 new tests;
  full suite at 353 passed across 57 files.
- `make lint && make test` green (backend `ruff`/`mypy`/`import-linter`;
  frontend `eslint`/`tsc`; both test suites).
- Manual QA performed against a real backend and browser, including
  two live auth-bypass attempts confirmed rejected with `401`, and
  confirmation that no pre-existing endpoint was accidentally gated.
- `docs/SDS/01_UI/016_Admin_Panel.md` added. `docs/architecture/06_SECURITY.md`
  gained a new "Admin panel authentication" section — the first
  feature to actually resolve part of that doc's own "Not implemented
  yet — No authentication/authorization on any endpoint" line (for the
  admin surface specifically; the repo-wide item remains open,
  explicitly deferred to `037_User_Profiles` per the Auth scope
  decision above). `ROADMAP.md`'s Phase 6 entry updated — **this
  closes Phase 6.** `CHANGELOG.md` updated.

## Sources

- `docs/architecture/06_SECURITY.md`'s own "Secrets management"
  section — the direct template for this feature's own "Auth scope
  decision" structure (decisions/rejected-alternatives/chosen-design),
  and for the env-only, never-DB-overridable credential reasoning.
- `016_Session_Memory`'s `SessionMemoryService` — the direct
  implementation precedent for `AdminAuthService`'s in-memory,
  injectable-clock, lazily-evicted session store.
- `035_File_Manager`'s "indistinguishable failure modes" principle
  (a traversal attempt and an unknown path both resolve to an
  identical `404`) — the direct precedent for this feature's own
  identical-`401`-regardless-of-reason design.

## Git

Branch `feature/048-admin-panel` (on top of `feature/035-file-manager`).
Conventional commits. `CHANGELOG.md` updated.
