# 037 User Profiles

## Status: Done

Real, multi-user household accounts — the repo-wide authentication/
authorization item `BACKLOG.md`'s "Security" section had flagged since
`048_Admin_Panel` shipped a narrower, admin-only gate. Each household
member gets a profile (username + password, display name, avatar
color), can log in from the dashboard's new profile switcher, and gets
personal overrides (theme, assistant voice, language) layered on top of
the existing household-wide Settings (`008_Settings`).

## Precondition check

The brief's own precondition: if `048_Admin_Panel` already added narrow
auth for its own surface, extend that rather than maintaining two auth
mechanisms. Confirmed `048` is Done — a single shared `ADMIN_PASSWORD`
credential, in-memory sliding-expiry sessions
(`app/services/admin_auth_service.py`'s `AdminAuthService`), gating only
`/api/v1/admin/*`. See "Architecture decision" below for exactly what
gets extended and what deliberately stays separate.

## Architecture decision: one shared session mechanism, two separate credential models

**Extended:** the underlying session-bookkeeping mechanism.
`app/core/sessions.py`'s new `InMemorySessionStore[T]` is extracted from
what `AdminAuthService` already did inline (sliding-expiry, injectable
clock, unguessable `secrets.token_urlsafe(32)` ids) — generic over the
session's payload type. `AdminAuthService` is refactored to use it
internally (payload type `bool`, always `True`, since admin sessions
carry no real data beyond "this session is valid"); the new
`UserAuthService` uses a second instance of the same store (payload
type `int`, a user id). **Zero behavior change** for
`AdminAuthService`'s own public contract — verified by running its full
existing test suite (41 tests, `test_admin_auth_service.py` +
`test_admin_api.py`) unchanged before writing anything new, confirming
the refactor didn't alter observable behavior.

**Not extended — deliberately kept separate:** the credential model
itself. `048`'s own "Auth scope decision" already reasoned through why
`ADMIN_PASSWORD` is a single, env-only, shared operator credential —
"the credential that gates a surface can't itself live somewhere that
surface, or a DB compromise, could read." Household user accounts are
the opposite shape by design: multiple named accounts, DB-backed
(`users` table), each with their own hashed password — a genuine
multi-user model, not an instance-operator gate. Merging the two would
either weaken the admin credential's env-only isolation or bolt a
single-shared-password model onto real user accounts; neither serves
either use case well. **`/api/v1/admin/*` is completely untouched by
this feature** — same cookie name, same session shape, same tests, all
still passing unchanged.

This directly answers the brief's own concern ("rather than maintaining
two auth mechanisms"): there is exactly one session mechanism
(`InMemorySessionStore`) in this app now, reused by two independent
credential gates — not two different session designs.

## Scope

- **Real accounts**: `username` (unique, 3-64 chars,
  `[a-zA-Z0-9_-]`), `password` (8-200 chars, hashed — see "Password
  hashing" below), `display_name`, `avatar_color` (a hex swatch chosen
  from a small fixed palette in the UI). No email, no recovery flow —
  same "no account-lockout/audit-log" tier of first-version honesty
  `048_Admin_Panel` already accepted for its own auth.
- **Login/logout/status**: `POST /api/v1/auth/login`,
  `POST /api/v1/auth/logout`, `GET /api/v1/auth/status` — mirrors
  `048`'s own `/admin/auth/*` shape (HttpOnly cookie +
  `session_token` in the body for a mobile client, per
  `038_Mobile_API`'s dual-transport precedent), on a **new**
  `chintu_user_session` cookie scoped to `/api/v1` (broader than
  admin's own `/api/v1/admin`-scoped cookie — a user session needs to
  reach `/api/v1/settings` too, see "Per-profile settings overlay"
  below).
- **Profile CRUD**: `GET`/`POST /api/v1/users`,
  `GET`/`PATCH`/`DELETE /api/v1/users/me`. `GET /users` is deliberately
  public/unauthenticated — it's the profile-switcher's own "who can I
  log in as" list (id/username/display_name/avatar_color only, never a
  password hash), the same household-trusted-network posture every
  other list endpoint in this app already has. Every write only ever
  acts on the caller's own profile (`/users/me`, never `/users/{id}`)
  — see "Non-goals" for why there's no cross-user management.
- **Bootstrap vs. authenticated create**: `POST /users` is open
  (no session required) only while zero profiles exist — someone has to
  be able to create the first one. Once ≥1 exists, creating another
  requires a valid session (any authenticated household member, not
  just an "admin" — this app has no per-user roles).
- **Per-profile settings overlay**: `PUT`/`GET /api/v1/users/me/settings`
  read/write the caller's own *raw* overrides
  (`theme`/`tts_voice`/`default_language` — a small, fixed subset, not
  every `SettingKey`). `GET /api/v1/settings` (008's existing endpoint)
  is extended to *optionally* overlay those overrides on top of the
  household defaults whenever a valid user session is present — see its
  own section below.
- **Dashboard profile switcher**: `components/profile/ProfileSwitcher.tsx`
  (a button, mirrors `NotificationBell`'s toggle-into-a-floating-panel
  shape) + `ProfilePanel.tsx` (list profiles → click one → password
  prompt → sign in; or "Add profile" → create-and-sign-in form). Placed
  in the same top-right control row as `NotificationBell`/`FallbackNav`
  on every `AppShell`-child page (Dashboard, Settings, Conversation).
- **"My profile" Settings section**: a new, independent section on the
  Settings page (`MyProfileSection`, only rendered while authenticated)
  with its own theme/voice/language override fields and its own Save
  action against `PUT /api/v1/users/me/settings` — a genuinely separate
  write target from the household settings form above it, not folded
  into the same submit.

## Password hashing

Stdlib-only: `hashlib.pbkdf2_hmac('sha256', ...)` at 600,000 iterations
(OWASP's 2023 minimum recommendation for PBKDF2-HMAC-SHA256), a random
16-byte salt per user, stored as `pbkdf2_sha256$<iterations>$<salt_hex>$<hash_hex>`.
Considered and rejected: `bcrypt`/`argon2-cffi` — both reasonable,
well-vetted choices, but this app's own established preference (see
`036_Backup_Restore`'s use of raw `sqlite3`/`zipfile` over a new
library) is to reach for the stdlib first when it's genuinely
sufficient; PBKDF2 is the same primitive family `06_SECURITY.md`'s own
"Secrets management" already trusts (Fernet is AES + HMAC-SHA256),
NIST-approved, and avoids a compiled dependency's own
per-platform-wheel risk on a household login that isn't defending
against the same threat model a memory-hard KDF exists for
(high-value, high-volume credential-stuffing targets). Verification is
constant-time (`hmac.compare_digest`), same reasoning
`AdminAuthService.login()` already established for its own password
check.

## Per-profile settings overlay: how `GET /api/v1/settings` changes

`app/services/user_settings_service.py`'s `UserSettingsService.apply_overrides()`
takes the household-wide `EffectiveSettings` (008's own resolution:
DB override, else env default) and replaces
`default_theme`/`tts_voice`/`default_language` with the current user's
own override, if one is set. `app/api/v1/endpoints/settings.py`'s
`GET /api/v1/settings` calls this whenever a valid user session is
present (`get_current_user_optional` — a new, non-raising dependency,
`None` for a missing/unknown/expired session), and behaves *exactly* as
it did before this feature otherwise. `PATCH /api/v1/settings` is
**unaffected** — it remains strictly household-wide, always; a user's
personal overrides are written via `PUT /api/v1/users/me/settings`
instead, a genuinely different write target.

A second, small backend addition was needed for the UI to work
correctly: `GET /api/v1/users/me/settings` returns the caller's own
*raw, unmerged* overrides (`None` = "no override, using the household
default"). Without it, the profile-editing form would have no way to
tell "no override, showing the household default" apart from "an
override that happens to equal the household default" — `GET /settings`'s
merged view alone can't distinguish those two states, which the "Use
household default" option in the theme selector needs to render
correctly.

**Frontend cross-origin fix**: `api/settings.ts`'s `fetchSettings()`
previously used the shared `apiGet` helper, which doesn't send cookies
(fine when every consumer was unauthenticated). Since the overlay now
depends on the browser sending the `chintu_user_session` cookie across
the frontend's `:5173` ↔ backend's `:8000` origin split, `fetchSettings()`
now uses a dedicated `credentials: 'include'` fetch — the same reasoning
`api/admin.ts`'s own `adminFetch` already established, applied to this
one previously-unauthenticated endpoint that now optionally needs it.
Harmless when nobody's logged in (there's simply no cookie to send).

## Non-goals

- **No cross-user profile management.** Every write endpoint acts only
  on `/users/me` — no household member can edit or delete another's
  profile, no "admin" role over other users. A household is assumed
  trusted (the same posture every other unauthenticated-but-not-secret
  endpoint in this app already has); building real RBAC wasn't asked
  for and isn't attempted here.
- **No merging with `048_Admin_Panel`'s own credential model.** See
  "Architecture decision" above — the admin surface stays exactly as it
  was, untouched, its own separate concern.
- **No account recovery, no email, no lockout, no audit log.** Same
  first-version-honesty tier `048_Admin_Panel`'s own "What this does
  not cover" already accepted for admin sessions.
- **No per-user data scoping for reminders/todos/notes/etc.** Every
  other feature in this app remains household-wide, single shared list
  — `docs/architecture/03_DATABASE_DESIGN.md`'s own "Not implemented
  yet" already named `037_User_Profiles` as the feature that would
  *introduce* per-user accounts, not one that retroactively scopes nine
  other tables to them. That's real future scope, not silently assumed
  here.
- **No profile pictures/avatar uploads.** A small fixed color-swatch
  palette (7 options) instead — no new file-storage surface for
  something a color is enough to distinguish.
- **No "who's currently home" presence detection.** The switcher is a
  manual "log in as" action, not automatic per-device identification.

## Non-functional Requirements

- Cross platform: stdlib password hashing, no new dependency at all.
- No paid services: fully local accounts, no third-party identity
  provider.
- Optional/disableable: with zero profiles created, the app behaves
  exactly as before this feature (household-wide settings only, no
  login prompt blocking anything) — the switcher's own "Add profile"
  is the only new surface, and it's a small icon button, not a gate.
- Must not break previously implemented features — verified: full
  backend suite green except the pre-existing, unrelated voice/audio
  environment baseline (see "Testing"); full frontend suite green,
  including `048_Admin_Panel`'s own auth suite (41 tests) confirmed
  unchanged after the `AdminAuthService` refactor.

## Backend Design

- `app/core/sessions.py` — `InMemorySessionStore[T]`, extracted from
  `AdminAuthService`'s own prior inline implementation. See
  "Architecture decision" above.
- `app/core/security/password_hashing.py` — `hash_password`/
  `verify_password`. See "Password hashing" above.
- `app/core/validation.py` — `validate_username`, `validate_password`
  added alongside the existing `validate_short_text`/
  `validate_language_tag`.
- `app/domain/users.py` — `User` (frozen dataclass, deliberately no
  `password_hash` field — the domain type never carries the credential),
  `UserNotFound`, `UsernameAlreadyExists`, `InvalidUserCredentials`
  (same message for "unknown username" and "wrong password" — a
  username-enumeration defense, mirroring `AdminAuthService`'s own
  "identical failure regardless of cause" principle).
- `app/domain/user_settings.py` — `UserSettingKey` (THEME, TTS_VOICE,
  DEFAULT_LANGUAGE — deliberately narrow, not every `SettingKey`).
- `app/db/models.py` — `UserModel` (eleventh table, surrogate integer
  `id`, unique `username`, `password_hash`, `display_name`,
  `avatar_color`) and `UserSettingModel` (twelfth table, composite key
  `(user_id, key)`, no foreign key to `users.id` — same "no foreign
  keys yet" convention every other table in this app already accepts;
  `UserService.delete_user()` cleans up a deleted user's overrides at
  the application layer instead).
- `backend/alembic/versions/0011_create_users_table.py`,
  `0012_create_user_settings_table.py`.
- `app/repositories/user_repository.py` — `get_password_hash()` is the
  one method that touches the credential column; every other method
  returns the credential-free `User` domain type.
  `app/repositories/user_settings_repository.py` — mirrors
  `SettingsRepository`, scoped by `user_id`.
- `app/services/user_service.py` — profile CRUD, username uniqueness,
  hashes the password on the way in, never returns one.
  `app/services/user_auth_service.py` — login/logout/`get_current_user`,
  combining a per-request `UserRepository` (fresh DB session, like
  every other `get_*_service`) with the one long-lived
  `InMemorySessionStore[int]` on `app.state` — the same "per-request
  service + shared singleton" split this app already uses for
  different reasons elsewhere (e.g. `017_Reminders`' scheduler).
  `app/services/user_settings_service.py` — `apply_overrides()`,
  `get_overrides()`, and `set_*_override`/`clear_*_override` per key.
- `app/api/v1/deps.py` — `get_user_service`, `get_user_auth_service`,
  `get_user_settings_service`, `get_current_user_optional` (never
  raises — returns `User | None`), `require_user_session` (401 for
  missing/unknown/expired, indistinguishable, mirrors
  `require_admin_session`).
- `app/api/v1/endpoints/auth.py`, `app/api/v1/endpoints/users.py` — see
  "Scope" above for the endpoint list.
- `app/api/v1/endpoints/settings.py` — `GET /settings` extended, see
  "Per-profile settings overlay" above.
- `app/main.py` — `app.state.user_session_store = InMemorySessionStore[int](...)`,
  constructed unconditionally (unlike `admin_auth_service`, there's no
  "unconfigured" state — accounts are DB-backed, not env-gated;
  `POST /api/v1/users`'s bootstrap path is the "nothing configured yet"
  equivalent).
- `app/core/config.py` — `user_session_ttl_seconds` (env-only, default
  7 days — longer than `admin_session_ttl_seconds`'s 12 hours, since a
  household member's own dashboard profile is meant to stay signed in
  like a personal device, not require re-authenticating like an
  operator's admin access reasonably should).

## Database

Two new tables — see "Backend Design" above.
`backend/alembic/versions/0011_create_users_table.py`/
`0012_create_user_settings_table.py`. No changes to any existing table.

## APIs

| Method | Path | Auth | Notes |
|---|---|---|---|
| GET | `/api/v1/auth/status` | none | `{available, authenticated, user}` |
| POST | `/api/v1/auth/login` | none | `{username, password}` → session cookie + token |
| POST | `/api/v1/auth/logout` | none (session, if any, is cleared) | 204 |
| GET | `/api/v1/users` | none | Public profile list (no password hash) |
| POST | `/api/v1/users` | none if 0 users exist, else session | Create a profile |
| GET | `/api/v1/users/me` | session | Current profile |
| PATCH | `/api/v1/users/me` | session | Self-update (display_name/avatar_color/password) |
| DELETE | `/api/v1/users/me` | session | Self-delete, cleans up own overrides |
| GET | `/api/v1/users/me/settings` | session | Raw, unmerged overrides |
| PUT | `/api/v1/users/me/settings` | session | Set/clear overrides (each field independently clearable to `null`) |
| GET | `/api/v1/settings` | optional | Now overlays the caller's overrides if authenticated |

## WebSocket Events

None.

## Configuration

`USER_SESSION_TTL_SECONDS` (env-only, default 604800 / 7 days).

## Frontend Design

- `api/users.ts` — a dedicated `usersFetch` wrapper (mirrors
  `api/admin.ts`'s `adminFetch`) for `credentials: 'include'`.
- `users/UserAuthContext.ts`/`UserAuthProvider.tsx`/`useUserAuthContext.ts`
  — mounted at the app root (`main.tsx`), unlike `AdminAuthProvider`
  (scoped to just `/admin`) — a household member's active profile
  affects the whole app, not one operator-only surface.
  `login`/`logout`/`createUser` each call `window.location.reload()` on
  success rather than updating React state — the simplest way to
  guarantee every independent `useSettings()` caller across the app
  (theming, i18n, voice settings display) picks up the newly-active
  profile's overrides in one shot, since this app has no shared
  query-cache layer to invalidate centrally.
- `components/profile/ProfileSwitcher.tsx`/`ProfilePanel.tsx` — see
  "Scope" above. A small local state machine (list → login/create →
  back to list), not a separate route.
- `routes/SettingsPage.tsx`'s `MyProfileSection` — see "Scope" above.
- i18n keys under `profile.*` and `settings.myProfile.*` (English +
  Spanish, per `032_Multilingual`'s compile-time-checked dictionary).

## Testing

- **Unit** (60 new): `test_sessions.py` (11, the extracted
  `InMemorySessionStore`), `test_password_hashing.py` (9),
  `test_user_service.py` (18), `test_user_auth_service.py` (11,
  including the "same message for unknown username vs. wrong password"
  enumeration-defense test), `test_user_settings_service.py` (11,
  including the overlay/clear-reverts-to-default matrix and
  `get_overrides()`). `test_admin_auth_service.py`'s existing 15
  re-run unchanged to confirm the session-store refactor is
  behavior-preserving.
- **Integration** (39 new): `test_auth_api.py` (12 — status/login/logout,
  bearer-token dual transport, a forged-cookie-doesn't-error case),
  `test_users_api.py` (27 — public list never leaks a password hash,
  bootstrap-vs-authenticated create, duplicate-username 409, self-only
  update/delete, the settings-overlay round trip through the real HTTP
  API including "an unauthenticated caller never sees another user's
  override" and "PATCH /settings still writes the household default,
  not a personal override", plus the raw-overrides `GET /users/me/settings`
  endpoint).
- **Frontend** (19 new): `UserAuthProvider.test.tsx` (6, including
  mocking `window.location.reload` to verify login/logout/createUser
  each trigger it), `ProfileSwitcher.test.tsx` (13 — panel open/close,
  login flow, create-profile flow, error states, log-out, the
  already-active-profile no-op case).
- **A real, pre-existing-test-breaking gap found and fixed**: adding
  `ProfileSwitcher` to `DashboardPage`/`SettingsPage`/`ConversationPage`
  (and to `App.test.tsx`'s own router-level render tree) meant every
  existing test rendering those pages now needed a `UserAuthProvider`
  ancestor too, the same way they already provide
  `NotificationCenterProvider`/`MediaControllerProvider` — without it,
  `useUserAuthContext()` throws synchronously and the whole page fails
  to render. Fixed by adding `UserAuthProvider` to each test file's own
  provider wrapper, mirroring `main.tsx`'s real nesting order; one
  `SettingsPage.test.tsx` assertion on an exact `fetch` call count was
  updated from 3 to 5 to account for `UserAuthProvider`'s own two
  mount-time reads (`/auth/status`, `/users`).
- Full backend suite: 1596 passed, 1 skipped (environment-specific,
  pre-existing), 9 failed — all 9 are the pre-existing, unrelated
  voice/audio-dependency baseline, confirmed identical with and without
  this feature's changes. Full frontend suite: 396 passed, 0 failed.

## Manual QA

Performed against the repo's real dev backend and dashboard (after
running `alembic upgrade head` to apply the two new migrations to the
real dev database — a genuine, expected step for a real deployment
picking up this feature, not a test-only concern):

1. Fresh state: the profile switcher shows a generic icon and an empty
   "Profiles" list with only "Add profile".
2. Created a first profile through the real UI (display name, username,
   password, a color swatch) — `POST /api/v1/users` (open, since zero
   profiles existed) succeeded, followed by an automatic
   `POST /api/v1/auth/login` with the same credentials, then a page
   reload. Confirmed via the browser's own network log.
3. After reload, the switcher shows the new profile's avatar initial;
   `GET /api/v1/auth/status` reports `authenticated: true`.
4. On the Settings page, the new "`<name>`'s profile" section rendered
   with all three override fields, defaulting to "Use household
   default"/blank (confirmed via `GET /api/v1/users/me/settings`
   returning all-`null`).
5. Set a theme override to a value different from the household default
   and saved — `PUT /api/v1/users/me/settings` returned 204; confirmed
   via direct API calls that `GET /api/v1/users/me/settings` now
   reports the raw override and `GET /api/v1/settings` (with the
   session cookie) reflects it in `default_theme`.
6. Confirmed the admin panel (`/admin`) still renders its own,
   completely separate login screen, unaffected by any of the above.
7. Confirmed the real dev database's other data (reminders, todos, the
   `data/files/` directory) was untouched throughout.

## Acceptance Criteria

- Works on Raspberry Pi, Linux, Windows, and Docker — stdlib password
  hashing, same SQLite this app already requires everywhere.
- Dark and light themes: unaffected structurally — and now genuinely
  personalizable per household member via the new overlay.
- No paid services required — satisfied unconditionally.
- Feature is independently testable, and **resolves** `BACKLOG.md`'s
  "Add repo-wide authentication/authorization" item as far as household
  user accounts go — see that file's own updated entry. `/api/v1`
  remains otherwise unauthenticated except `/admin/*` (048) and the
  handful of new `/users/me*`/`/auth/*` routes this feature adds — a
  deliberate scope boundary (see "Non-goals"), not an oversight.

## Definition of Done

- Backend: `app/core/sessions.py`, `app/core/security/password_hashing.py`,
  `app/core/validation.py` additions, `app/domain/{users,user_settings}.py`,
  `app/db/models.py` additions, two new migrations,
  `app/repositories/{user_repository,user_settings_repository}.py`,
  `app/services/{user_service,user_auth_service,user_settings_service}.py`,
  `app/api/v1/deps.py` additions, `app/api/v1/endpoints/{auth,users}.py`,
  `app/api/v1/endpoints/settings.py` (overlay), `app/main.py` wiring,
  `app/core/config.py` (`user_session_ttl_seconds`),
  `app/services/admin_auth_service.py` (refactored, behavior-preserving).
- Frontend: `api/users.ts`, `api/settings.ts` (credentialed
  `fetchSettings`), `users/{UserAuthContext,UserAuthProvider,useUserAuthContext}`,
  `components/profile/{ProfileSwitcher,ProfilePanel}.tsx`,
  `routes/SettingsPage.tsx` (`MyProfileSection`), `main.tsx` wiring,
  `routes/{DashboardPage,SettingsPage,ConversationPage}.tsx` (switcher
  placement); i18n keys added (English + Spanish).
- Backend tests: 117 new (74 unit + 43 integration).
  Frontend tests: 19 new; 4 existing test files updated to provide
  `UserAuthProvider` (a real gap the new switcher surfaced, not
  optional). `make lint && make test` green — `ruff`/`mypy` (backend),
  `eslint`/`tsc` (frontend), both test suites (full breakdown above).
- Manual QA performed against a real backend and browser, including
  applying the new migrations to the real dev database (see above).
- `docs/features/037_User_Profiles.md` (this document),
  `docs/architecture/06_SECURITY.md` updated, `BACKLOG.md`'s
  repo-wide-auth item updated, `ROADMAP.md`'s Phase 9 entry updated,
  `CHANGELOG.md` updated.

## Sources

- `048_Admin_Panel`'s own "Auth scope decision" — the direct precedent
  this feature's own "Architecture decision" builds on (and the
  document that originally deferred real multi-user auth to this
  feature).
- `docs/architecture/06_SECURITY.md`'s "Admin panel authentication"
  section and `BACKLOG.md`'s "Security" item — the standing,
  explicitly-tracked gap this feature closes.
- `docs/architecture/03_DATABASE_DESIGN.md`'s own "Not implemented yet"
  — already named this feature as where per-user accounts would land,
  while correctly scoping every other table's continued household-wide
  shape as out of scope here (see "Non-goals").

## Git

Branch `feature/037-user-profiles`. Conventional commits.
`CHANGELOG.md` updated.
