# 06 Security

Status: baseline decisions made during Project Setup; secrets management
(encryption at rest for API keys/tokens) is now implemented — see "Secrets
management" below. No authentication/authorization exists yet (nothing
today requires a user account).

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

## Not implemented yet

- No authentication/authorization on any endpoint — everything under
  `/api/v1` is unauthenticated. Add this before any feature exposes
  sensitive data or write operations.
- No rate limiting, no HTTPS termination (expected to be handled by
  whatever reverse proxy sits in front of this in a real deployment — not
  yet documented here since no deployment guide beyond Docker Compose exists).
- No dependency-vulnerability scanning wired into CI yet (see [BACKLOG.md](../../BACKLOG.md)).

Revisit this document as soon as the first feature introduces user
accounts (`037_User_Profiles`) — encryption at rest for API tokens/OAuth
credentials is now handled (see "Secrets management" above).
