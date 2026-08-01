# 06 Security

Status: baseline decisions made during Project Setup; secrets management
(encryption at rest for API keys/tokens) is now implemented — see "Secrets
management" below. Path-traversal-safe sandboxed file access is now
implemented — see "Sandboxed file access" below. A minimal, single-
credential admin panel auth gate is now implemented — see "Admin panel
authentication" below. `040_Web_App` closed the admin login's own
missing rate limiting and added baseline security response headers plus
a WebSocket origin check — see "Public/remote access hardening
(040_Web_App)" below. Real, DB-backed household user accounts are now
implemented — see "Household user authentication (037_User_Profiles)"
below — resolving `BACKLOG.md`'s "Add repo-wide authentication" item as
far as household member accounts go; every other `/api/v1` endpoint
(reminders, todos, notes, etc.) remains household-wide/unauthenticated
by deliberate scope, not an oversight.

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
  avoids OAuth, so it did not trigger the "secrets-management story
  before Phase 5" item below** — it was flagged as the first feature
  needing OAuth against a third-party provider, and deliberately scoped
  itself to Google Calendar's own read-only "secret address in iCal
  format" feed instead of resolving that item early. See the "Secrets
  management" section below for where that item was actually resolved,
  one feature later.

## Secrets management (resolves the "before Phase 5" item)

`023_Weather` was the first feature genuinely needing a real API key
(OpenWeatherMap's), so this is where `BACKLOG.md`'s **"Decide a
secrets-management story before Phase 5 (Media & Info) integrations need
API keys/OAuth tokens"** item gets resolved — designed once here, as
shared groundwork every later Phase 5 integration (`024_News`,
`025_Spotify`, `026_YouTube`, `027_Photo_Frame`, `028_Media_Controller`)
consumes rather than re-solving.

### Why not a plain Setting (like `022`'s calendar URL)

`022_Google_Calendar`'s ICS feed URL was deliberately stored as a plain,
unencrypted `SettingModel` row — defensible *for that specific credential
shape* (read-only, user-revocable via Google's own UI, scoped to one
calendar, not a real OAuth token — see that feature's own "Precondition
check"). A real third-party API key or OAuth access/refresh token is a
different risk class: broader-scoped, provider-revocable only through
the provider's own account settings, and exactly the kind of value
`BACKLOG.md`'s item warned "plain `.env` won't be appropriate" for.
Storing it in the same plaintext `settings` table would just move the
problem from `.env` to SQLite without solving it.

### Why not an OS keyring

The `keyring` Python package (Windows Credential Manager / macOS
Keychain / Linux Secret Service) was considered and rejected: this app's
primary deployment targets are headless Linux (Raspberry Pi) and Docker
containers, neither of which reliably runs a Secret Service daemon (or
any keyring backend at all) out of the box. A mechanism that silently
degrades — or simply fails — on two of four required platforms
(Raspberry Pi, Linux, Windows, Docker) isn't "designed once," it's
designed once *and* patched per-platform later. Revisit only if a future
desktop-first client (`040_Web_App`'s companion, if one becomes native)
makes OS-keyring integration genuinely worthwhile as an *additional*,
optional backend — not a replacement for the mechanism below.

### Why not a full external vault (HashiCorp Vault, etc.)

Rejected as disproportionate: this app is single-tenant and
self-hosted, with no multi-team access-policy requirement, no dynamic
credential leasing need, and (per `CLAUDE.md`) a hard constraint against
requiring any paid/hosted service for core functionality. Running an
always-on Vault server on Raspberry-Pi-class hardware for a household
assistant's Spotify/weather API keys is real, ongoing operational
overhead (a new service to patch, back up, and keep available) bought
for guarantees this app doesn't need yet. Revisit if/when
`037_User_Profiles` introduces genuine multi-tenant access policies.

### The chosen design: an encrypted table + one env-only master key

- **`secrets` table** (`backend/app/db/models.py`'s `SecretModel`,
  migration `0008_create_secrets_table.py`) — the eighth real table,
  generic key/value shape like `settings`/`context_facts`
  (`name` primary key, arbitrary caller-chosen string like
  `context_facts.key`, not a fixed enum like `SettingKey`). The critical
  difference: the `ciphertext` column never holds a plaintext value.
- **Fernet symmetric encryption** (`cryptography` package,
  `backend/app/core/secrets/fernet_encryptor.py`'s `FernetEncryptor`) —
  AES-128-CBC + HMAC-SHA256 authenticated encryption, a single
  well-vetted primitive rather than a hand-rolled scheme. `cryptography`
  is Apache-2.0/BSD-3-Clause dual-licensed, actively maintained, and ships
  prebuilt wheels including ARM (Raspberry Pi) — same "always a base
  dependency" tier as `httpx`.
- **`SECRET_ENCRYPTION_KEY`** (env-only, *never* DB-overridable — the
  database is exactly what this key protects, so the key itself must
  live outside it, same tier as `CORS_ORIGINS`). Generate one with
  `python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"`.
  Unset (the default) means secret storage is unavailable: every Phase 5
  feature needing a credential degrades to its own "not configured"
  message, the same fail-soft posture `search_provider_url`/
  `google_calendar_ics_url` already established for their own optional
  integrations — this **never** falls back to storing a secret in
  plaintext.
- **No key rotation, no recovery path.** Losing `SECRET_ENCRYPTION_KEY`
  makes every already-stored secret permanently undecryptable — there is
  no recovery, only re-entering each secret after setting a new key. This
  is a deliberate, accepted limitation for a first version (same
  household-wide, no-per-user-scoping limitation Settings/Context Memory
  already accept), not an oversight; document this operational risk to
  operators (see `backend/.env.example`'s own comment).

### The service contract (`app/services/secrets_service.py`)

`SecretsService.set_secret(name, value)` / `.get_secret(name)` /
`.delete_secret(name)` / `.list_secret_names()` — the shared groundwork
every Phase 5 feature consumes directly (in-process, not over HTTP).
`get_secret()` is for trusted server-side callers only; **no REST
endpoint ever returns a decrypted value.** Two API shapes exist, and a
new feature should pick the second one:

1. **Generic introspection** (`GET /api/v1/secrets` — names only, never
   values; `DELETE /api/v1/secrets/{name}` — idempotent revoke) — an
   admin/debugging surface covering every stored secret regardless of
   which feature owns it, mirroring `033_Context_Memory`'s own
   inspectable/revocable principle (nothing retained that can't be seen
   or erased) extended to secrets, minus ever exposing a value.
2. **Feature-scoped write endpoints** — each integration exposes its own
   friendly, validated endpoint that calls `SecretsService` internally
   (`023_Weather`'s `PUT`/`DELETE /api/v1/weather/api-key`, returning
   only `{"configured": bool}`, never the key). This is the primary write
   path; the generic router deliberately has no generic
   `PUT`/`POST /api/v1/secrets`, so each secret keeps whatever
   feature-specific validation/UX it needs (e.g. Weather's own Settings
   field) instead of a one-size-fits-all form.

A DB-overridable *Setting* (like `023_Weather`'s own `weather_location`)
and a *Secret* (its API key) commonly pair up for the same feature —
non-sensitive configuration stays a plain Setting; only the actual
credential goes through `SecretsService`. Follow that split, not "put
everything related to one feature in one place."

### Testing

Unit tests inject a fake `Encryptor` (mirrors `SearchProvider`/
`CalendarProvider`'s own fake-in-tests precedent) — never real Fernet
in `SecretsService`'s own test suite. Integration tests install a real
`FernetEncryptor` onto `app.state.secret_encryptor` after `create_app()`
(mirroring `test_calendar_api.py`'s pattern for swapping in a fake
provider), since `tests/conftest.py`'s default `client` fixture has no
`SECRET_ENCRYPTION_KEY` configured. See `test_fernet_encryptor.py`,
`test_secrets_service.py`, `test_secrets_api.py`, and `test_weather_api.py`.

## Sandboxed file access (`035_File_Manager`)

`035_File_Manager` is the first feature that lets a caller name an
arbitrary path and get filesystem read/write access back — a
different risk class from every prior feature (which either touch no
filesystem at all, or read a fixed, non-recursive directory like
`027_Photo_Frame`'s photo folder). Flagged security-sensitive by its
own brief; this section documents the containment design at the same
tier `023_Weather`'s "Secrets management" section got, rather than
leaving it only in the feature's own doc as `027_Photo_Frame`'s much
narrower traversal defense did.

### The threat

A `path` (query/form parameter, used by list/upload-target/delete/
content) and a `filename` (multipart upload field) are both
attacker-controlled inputs: nothing about HTTP prevents a client from
sending `../../etc/passwd`, `C:\Windows\System32`, a null-byte-
embedded string, or a Windows-style `..\..\` sequence regardless of
which OS the server actually runs on.

### The chosen design: one containment choke point, checked before every filesystem call

`app/core/files/local_directory_provider.py`'s `LocalDirectoryFileProvider`
routes every public method (`list_dir`/`write_file`/`delete_file`/
`resolve_file`) through one private `_safe_join`, which rejects, in
order:

1. **A null byte anywhere in the input** — some C-backed filesystem
   APIs truncate at a null byte, letting a crafted suffix smuggle a
   different meaning past a check that inspected the full string.
2. **An absolute path, checked *before* ever joining** — both POSIX
   (`/etc/passwd`) and Windows (`C:\Users`, `\\server\share`)
   conventions, regardless of the host OS, via
   `PurePosixPath(...).is_absolute()`/`PureWindowsPath(...).is_absolute()`.
3. **A `..` component that would resolve outside the sandbox root**
   (including through a symlink inside the sandbox pointing outside
   it) — both the root and the candidate are resolved
   (`Path.resolve()`, which follows symlinks), and the candidate must
   be `relative_to` the resolved root; any `ValueError`/`OSError`
   during that is treated as rejection.

Backslashes are normalized to forward slashes **before** any of the
above, so a Windows-style traversal attempt is caught identically on
every host OS.

### Why resolve-then-`relative_to`, not a string-prefix check

A simpler "does the result start with the sandbox root's string"
check was considered and rejected: it doesn't follow symlinks (one
pointing outside the sandbox would pass a string check but genuinely
resolve outside it), and it's vulnerable to `Path.__truediv__`
silently *discarding* the base path when the right-hand operand is
absolute (`Path("/sandbox") / "/etc/passwd" == Path("/etc/passwd")`,
not an error) — the same gotcha `027_Photo_Frame`'s own
`resolve_path()` already had to account for. `_safe_join` is a direct
extension of that established precedent, not a new pattern.

### Upload-specific defenses

- **Filename validation is a separate, independent check from path
  validation** (`FileManagerService._validate_filename`): rejects
  blank, a null byte, any path separator, `.`/`..`, and anything over
  255 characters — a filename must never itself introduce directory
  structure.
- **Exclusive-create, not check-then-write**: `write_file` opens with
  `"xb"` mode, atomically failing if the target already exists —
  avoiding a TOCTOU race between a separate existence check and a
  later write.
- **A hard upload-size cap enforced by counting actual bytes read**,
  not by trusting the client-supplied `Content-Length` header
  (`app/api/v1/endpoints/files.py`'s `_read_capped`, reading in fixed
  chunks and aborting the moment the running total exceeds
  `FILE_MANAGER_MAX_UPLOAD_BYTES`).

### Fail-soft, information-non-leaking by design

A traversal attempt, an absolute path, and a genuinely unknown path
all resolve to the identical outcome (`404 Not Found`) — the API
never distinguishes "doesn't exist" from "would have escaped the
sandbox," so nothing is learned from the difference. A symlink inside
the sandbox that resolves outside it is silently omitted from
directory listings rather than shown with an error or its real
target.

### Testing

`tests/unit/test_local_directory_file_provider.py` and
`tests/integration/test_files_api.py` both include a dedicated,
parametrized attack-case matrix (relative traversal at multiple
depths and through a subdirectory, absolute paths in both POSIX and
Windows conventions, backslash-based traversal, null bytes, a
symlink escaping the sandbox) exercised against every public method
and every REST endpoint — the integration suite proves the defense
holds through FastAPI's own path/query decoding, not just at the
provider's own unit level. See
[docs/features/035_File_Manager.md](../features/035_File_Manager.md)'s
own "Security design" section for the full writeup this summarizes.

## Admin panel authentication (`048_Admin_Panel`)

`048_Admin_Panel` is the first feature in this app requiring any
authentication at all — flagged security-sensitive by its own brief,
since an admin panel is exactly the "sensitive data or write
operations" surface the item below already warned about. **Explicitly
scoped to just this one surface, not a repo-wide fix** — see
[docs/features/048_Admin_Panel.md](../features/048_Admin_Panel.md)'s
own "Auth scope decision" for the full reasoning behind that choice
(confirmed with the user before implementation, since it's an
architecture-scope decision, not one to assume unilaterally) and for
why repo-wide, multi-user authentication remains explicitly deferred
to `037_User_Profiles`.

### The design

- **One shared credential, one role.** `ADMIN_PASSWORD` (env-only,
  never DB-overridable — same tier as `SECRET_ENCRYPTION_KEY`: the
  credential that gates a surface can't live somewhere that surface,
  or a DB compromise, could read). Unset (default) disables the admin
  panel entirely.
- **In-memory sessions**, mirroring `016_Session_Memory`'s own
  `SessionMemoryService` shape (injectable clock, lazy eviction, no
  scheduled sweep). A backend restart clears every session — expected,
  not a gap.
- **Constant-time password comparison** (`hmac.compare_digest`) — a
  naive `==` leaks timing information about how many leading
  characters matched, letting an attacker recover the password
  incrementally.
- **Unguessable session ids** (`secrets.token_urlsafe(32)`, 256 bits
  of CSPRNG entropy) carried in an `HttpOnly`, `SameSite=Lax` cookie
  scoped to the `/api/v1/admin` path only.
- **Identical failure responses regardless of cause**: a missing
  cookie, an unknown session id, an expired one, and calling a
  protected route when the panel isn't even configured all return the
  same `401` — nothing leaks about *why*, the same "don't distinguish
  a near-miss from a total miss" principle `035_File_Manager`'s own
  path-traversal defense already established (a traversal attempt and
  an unknown path both resolve to an identical `404`).

### What this does not cover

No account lockout, no audit log — documented honestly as accepted
limitations for a first version (see the still-open items below), not
silently absent. Every other `/api/v1` endpoint remains exactly as
unauthenticated as before this feature; only `GET /api/v1/admin/overview`
is gated. **Rate limiting on login attempts is now closed** — see
"Public/remote access hardening (`040_Web_App`)" below.

### Testing

`tests/unit/test_admin_auth_service.py` covers login/logout/validate
plus a full sliding-expiry matrix via an injectable fake clock.
`tests/integration/test_admin_api.py` includes a dedicated auth-bypass
suite exercised against the real HTTP layer: no cookie, a forged
garbage cookie, a session id genuinely issued by a *different*
`AdminAuthService` instance (simulating state from before a restart),
and calling the protected route with any cookie while the panel isn't
configured at all — all confirmed rejected with `401`.

## Household user authentication (`037_User_Profiles`)

`037_User_Profiles` is where the repo-wide authentication/authorization
item `BACKLOG.md`'s "Security" section had flagged since `048_Admin_Panel`
shipped a narrower, admin-only gate gets resolved — real, DB-backed
household member accounts (username + hashed password, display name,
avatar color), each with a personal settings overlay layered on top of
the existing household-wide Settings (`008_Settings`). See
[docs/features/037_User_Profiles.md](../features/037_User_Profiles.md)
for the full "why".

### The design

- **One shared session mechanism, two separate credential models.**
  `app/core/sessions.py`'s new `InMemorySessionStore[T]` — extracted
  from what `AdminAuthService` already did inline (sliding-expiry,
  injectable clock, unguessable `secrets.token_urlsafe(32)` ids) — is
  now the single session-bookkeeping implementation this app has.
  `AdminAuthService` was refactored to use an instance of it internally
  (verified behavior-preserving: its full pre-existing test suite, 41
  tests, passes unchanged); `UserAuthService` uses a second, independent
  instance. **The credential models themselves stay deliberately
  separate**: `ADMIN_PASSWORD` remains the single, env-only, shared
  operator credential `048_Admin_Panel`'s own "Auth scope decision"
  already established reasoning for; household accounts are the
  opposite shape — multiple named, DB-backed accounts, each with their
  own hashed password. `/api/v1/admin/*` is completely untouched by
  this feature.
- **Password hashing is stdlib-only**: `hashlib.pbkdf2_hmac('sha256',
  ...)` at 600,000 iterations (OWASP's 2023 minimum recommendation for
  PBKDF2-HMAC-SHA256), a random 16-byte salt per user
  (`app/core/security/password_hashing.py`). `bcrypt`/`argon2-cffi`
  were considered and rejected — both reasonable, but this app's own
  established preference is to reach for the stdlib first when it's
  genuinely sufficient (see `036_Backup_Restore`'s own use of raw
  `sqlite3`/`zipfile` over a new library), and PBKDF2 is the same
  primitive family this document's own "Secrets management" section
  already trusts (Fernet is AES + HMAC-SHA256). Verification is
  constant-time (`hmac.compare_digest`), same reasoning
  `AdminAuthService.login()` already established.
- **The same message for "unknown username" and "wrong password"**
  (`InvalidUserCredentials`) — a username-enumeration defense, the same
  "identical failure regardless of cause" principle
  `AdminAuthService`'s own docstring already established for admin
  login.
- **A new, broader-scoped session cookie**: `chintu_user_session`,
  scoped to `/api/v1` (wider than the admin cookie's own
  `/api/v1/admin` scope) — a user session needs to reach
  `GET /api/v1/settings` too, since that endpoint now optionally
  overlays the caller's personal theme/TTS-voice/language override on
  top of the household default when a valid session is present. An
  unauthenticated caller's response is byte-for-byte unchanged from
  before this feature.
- **Self-service only, no cross-user management.** Every write endpoint
  acts on `/users/me`, never `/users/{id}` — no household member can
  edit or delete another's profile, and this app has no per-user roles
  or admin-over-other-users concept. `GET /api/v1/users` (the
  profile-switcher's own "who can I log in as" list) is deliberately
  public — id/username/display_name/avatar_color only, never a password
  hash — the same household-trusted-network posture every other list
  endpoint in this app already has.

### What this does not cover

No account recovery, no email, no lockout, no audit log — same
first-version-honesty tier `048_Admin_Panel`'s own admin sessions
already accepted. No per-user data scoping for any other feature
(reminders, todos, notes, context memory, etc. all remain
household-wide, single shared lists) — see `037_User_Profiles`'s own
"Non-goals" for why that's a deliberate, documented scope boundary, not
partial coverage of this item.

### Testing

`tests/unit/test_sessions.py` (the extracted `InMemorySessionStore`),
`tests/unit/test_password_hashing.py`, `tests/unit/test_user_service.py`,
`tests/unit/test_user_auth_service.py` (including the
same-message-for-unknown-vs-wrong-password enumeration-defense test),
`tests/unit/test_user_settings_service.py`. `tests/integration/test_auth_api.py`/
`test_users_api.py` exercise the real HTTP layer: public list never
leaks a password hash, bootstrap-vs-authenticated profile creation,
self-only update/delete, and the settings-overlay round trip including
"an unauthenticated caller never sees another user's override".
`tests/unit/test_admin_auth_service.py`'s existing suite re-run
unchanged to confirm the session-store refactor didn't alter
`AdminAuthService`'s own observable behavior.

## Public/remote access hardening (`040_Web_App`)

`040_Web_App` reviewed this app's reachability beyond a trusted LAN and
closed three concrete gaps — see
[docs/features/040_Web_App.md](../features/040_Web_App.md) for the full
"why", including its own "Precondition check" establishing that this
feature hardens the existing dashboard (`frontend-dashboard/`) rather
than building a second one.

- **Admin login rate limiting** (`app/core/rate_limit.py`'s
  `RateLimiter`, wired into `POST /admin/auth/login` only) — closes the
  "no rate limiting on login attempts" half of `048_Admin_Panel`'s own
  "What this does not cover" above. Fixed-window, per-client-IP,
  `ADMIN_LOGIN_RATE_LIMIT_MAX_ATTEMPTS`/`ADMIN_LOGIN_RATE_LIMIT_WINDOW_SECONDS`
  (env-only, default `10`/`60s`). Deliberately scoped to this one
  endpoint, not a blanket limiter across `/api/v1` — see that feature's
  own "Non-goals" for why a general-purpose limiter was rejected.
- **Baseline security response headers**
  (`app/core/security_headers.py`'s `SecurityHeadersMiddleware`, and
  the mirrored headers in `frontend-dashboard/nginx.conf`):
  `X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`,
  `Permissions-Policy`. Deliberately **no** `Strict-Transport-Security`
  and **no** `Content-Security-Policy` — see that feature's own
  "Non-goals" for why each is still an honest, open gap rather than a
  guess. `Permissions-Policy`'s `microphone` directive changed from
  `microphone=()` to `microphone=(self)` in `051_Browser_Wake_Word` — a
  viewer who opts into `browser_wake_word_enabled` (default `false`) now
  genuinely needs `getUserMedia` access to run client-side wake-word
  detection; `(self)` scopes that to this app's own origin only, never a
  wildcard or a delegated third party. `geolocation`/`camera` are
  untouched, still never needed.
- **WebSocket origin check** (`app/core/ws_origin.py`'s
  `is_allowed_ws_origin`, wired into both `/ws/conversation` and
  `/ws/notifications`) — `CORSMiddleware` never covered the WebSocket
  handshake at all; both sockets were previously reachable, and would
  push live data, from any origin regardless of `CORS_ORIGINS`. Reuses
  the exact same allow-list REST already enforces, rather than a second
  origin policy.
- **WebSocket session identity, private-session-negotiation only**
  (`052_Cloud_Voice_Endpoints`, `052e`) — `/ws/conversation` itself
  remains origin-checked but otherwise **unauthenticated**, same as
  always; the household global broadcast is unauthenticated by design
  (see that epic's own Design Decision 1). What `052e` adds is narrower:
  `app/api/v1/deps.py`'s `get_current_websocket_user` resolves the
  `chintu_user_session` cookie during the WS handshake (mirroring
  `get_current_user_optional`'s own REST behavior) purely so a connection
  that sends a `capability_report` requesting `wants_private` can be told
  `mode: "private"` only when genuinely backed by a real, authenticated
  household session — never a bare unauthenticated request. See
  `app/core/voice/session_manager.py`'s own module docstring for the
  current, honest limit of what "private" means today: the negotiation
  itself is real and authenticated, but no separate private-audio-
  delivery channel exists yet — every session's actual voice traffic
  still flows through the same global broadcast regardless of negotiated
  mode (tracked in `BACKLOG.md`, not silently unimplemented).

## Not implemented yet

- No per-user data scoping for any feature besides accounts themselves
  — reminders/todos/notes/context memory/etc. all remain household-wide,
  single shared lists, unauthenticated. `037_User_Profiles` added real
  accounts and a `/users/me`-scoped self-service surface, not
  per-feature RBAC across the rest of the app — see that feature's own
  "Non-goals" for why that's a deliberate scope boundary, not partial
  coverage.
- No HTTPS termination, no `Strict-Transport-Security`, no
  `Content-Security-Policy` — expected to be handled by whatever
  reverse proxy sits in front of this in a real deployment; see
  `docs/architecture/07_DEPLOYMENT.md`'s "Exposing beyond your LAN".
- No account lockout, no audit log for the admin panel *or* household
  accounts — see "Admin panel authentication"'s own "What this does not
  cover" and "Household user authentication"'s own "What this does not
  cover" above.
- No general-purpose rate limiting across `/api/v1` — only the admin
  login endpoint has one; see "Public/remote access hardening" above.
  (Household login has no rate limiter of its own yet either — a real,
  tracked gap, not an oversight to silently ignore.)
- No dependency-vulnerability scanning wired into CI yet (see [BACKLOG.md](../../BACKLOG.md)).
