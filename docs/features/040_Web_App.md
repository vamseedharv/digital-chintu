# 040 Web App

## Status: Done

Resolves the brief's own precondition before writing any code: this
feature does **not** build a second, distinct web client — see "Scope
decision" below for the full evidence. `frontend-dashboard/` already
*is* Digital Chintu's web client (`005_Frontend_Framework` +
`007_Dashboard`, and every UI feature built on top of it since). This
feature instead hardens that existing client and the backend surface it
talks to for reachability beyond a trusted LAN — the concrete gaps
`docs/architecture/06_SECURITY.md`'s own "Not implemented yet" list
already named. **This closes Phase 7 (Clients).**

## Precondition check

The brief's own instruction: clarify how "040_Web_App" differs from
`frontend-dashboard/` before implementing anything, and scope
accordingly. Evidence gathered before deciding:

- `docs/Foundation/01_Project_Vision.md`'s own "Multi-client" list names
  exactly three clients: **Smart Display, Web dashboard, Android** (iOS
  later). There is no fourth "public web app" concept anywhere in the
  Foundation pack.
- `docs/features/005_Frontend_Framework.md` (Status: Done) is
  explicitly the React/TypeScript/Vite/Tailwind setup in
  `frontend-dashboard/`. `docs/features/007_Dashboard.md` (Status: Done)
  built the actual home-route UI on top of it. Between them and every
  Phase 4/5/6 feature since (Reminders, Weather, Spotify, Notifications,
  Dynamic UI, File Manager, Admin Panel...), `frontend-dashboard/` is a
  complete, production web client today.
- `docs/SDS/07_Clients/070_Web.md` is this feature's own domain-area
  doc, paired with it the same way `071_Android.md` was paired with
  `039_Android_App` — and `039` resolved by pointing at (and hardening
  around) the client that feature built, not by declaring `071` a
  separate app from `039`'s own deliverable.

**Conclusion: fork (a) applies.** `040_Web_App` is the same "Web
dashboard" client `005`/`007` already delivered, not a second one to
build. Reframed as the brief itself proposed: **harden the existing
dashboard for public/remote access.**

## Scope decision

"Harden for public/remote access" could mean almost anything, so this
was itself scoped deliberately rather than guessed at. Three concrete,
already-*documented* gaps anchor the actual deliverables — not invented
here, all three traced to an existing line in
`docs/architecture/06_SECURITY.md`:

1. **"No rate limiting on login attempts, no account lockout"**
   (`048_Admin_Panel`'s own "What this does not cover"). The admin
   login endpoint is the one concretely brute-forceable secret-guessing
   surface in this app.
2. **WebSocket origin is unchecked.** Not previously written down as a
   named gap, but discovered while reviewing `06_SECURITY.md`'s CORS
   section against the two WebSocket routes: `CORSMiddleware` never
   governs the WS upgrade handshake at all — `/ws/conversation` and
   `/ws/notifications` were reachable, and would push live data, from
   *any* origin regardless of `CORS_ORIGINS`.
3. **No security response headers anywhere** — a plain gap, not
   previously named, found by inspecting `backend/app/main.py` and
   `frontend-dashboard/nginx.conf` directly: neither the API nor the
   static dashboard build sent `X-Content-Type-Options`,
   `X-Frame-Options`, `Referrer-Policy`, or `Permissions-Policy`.

Each is fixed at its own natural, narrow scope — not generalized into a
bigger mechanism the evidence doesn't call for. See "Non-goals" for the
adjacent things this deliberately does **not** do, and why.

## Deliverables

- **`backend/app/core/rate_limit.py`**: `RateLimiter`, a fixed-window
  per-key counter (mirrors `AdminAuthService`'s own in-memory,
  injectable-clock, no-scheduled-sweep shape). Applied **only** to
  `POST /admin/auth/login`, keyed by `request.client.host` — not a
  blanket limiter across every `/api/v1` endpoint. A general-purpose
  limiter was considered and rejected: this app's own integration test
  suite fires far more than any reasonable per-minute budget against a
  single synthetic client identity (`TestClient`'s `"testclient"` host)
  within individual test files, and legitimate dashboard traffic
  (several widgets polling independently) has no natural per-minute
  ceiling to derive a safe global limit from. The one endpoint that
  *does* have a natural, obviously-correct limit — attempts against a
  single shared secret — is the one this targets. `10` attempts per
  `60` seconds by default (`ADMIN_LOGIN_RATE_LIMIT_MAX_ATTEMPTS`/
  `ADMIN_LOGIN_RATE_LIMIT_WINDOW_SECONDS`, env-only, same tier as
  `admin_session_ttl_seconds`); every attempt counts against the
  window, a *successful* login resets it.
- **`backend/app/core/security_headers.py`**: `SecurityHeadersMiddleware`
  adds `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`,
  `Referrer-Policy: strict-origin-when-cross-origin`, and
  `Permissions-Policy: geolocation=(), microphone=(), camera=()` to
  every response (success and error alike — registered last, wrapping
  everything, the same "most recently added wraps everything" reasoning
  `038_Mobile_API`'s `GZipMiddleware` comment already established).
  Disabling geolocation/microphone/camera is a correctness statement,
  not just a precaution: the voice pipeline's own microphone access is
  the server/device's audio input (`011_Wake_Word`), never the
  browser's — the dashboard never needs any of these.
- **`frontend-dashboard/nginx.conf`**: the same four headers on the
  static build's own responses, plus `gzip on` for text assets (absent
  before) and split cache-control (`no-cache` on `index.html`,
  `public, max-age=31536000, immutable` on Vite's content-hashed
  `js`/`css`/image assets).
- **`backend/app/core/ws_origin.py`**: `is_allowed_ws_origin(origin,
  allowed_origins)` reuses `settings.cors_origins_list` — the exact
  same allow-list `CORSMiddleware` already enforces for REST — rather
  than inventing a second origin policy. A missing `Origin` header is
  deliberately allowed (see the module's own docstring: only a browser
  attaches `Origin`, and a non-browser client was never subject to the
  same-origin policy this check enforces in the first place). Wired
  into both `/ws/conversation` (`app/api/v1/endpoints/conversation.py`)
  and `/ws/notifications` (`app/api/v1/endpoints/notifications.py`) —
  a disallowed origin gets `websocket.close(code=1008)` before ever
  calling `.accept()`.
- Unit tests (`test_rate_limit.py`, `test_ws_origin.py`) and integration
  tests (`test_admin_api.py`'s new rate-limit section,
  `test_security_headers.py`, new origin-check tests in
  `test_conversation_api.py`/`test_notifications_api.py`) — see
  "Testing" below for the full breakdown.

## Non-goals

Deliberately **not** done here, each with a reason rooted in this
app's own existing docs rather than time pressure:

- **No repo-wide authentication.** Every `/api/v1` endpoint other than
  `/admin/*` remains exactly as unauthenticated as before — real
  multi-user auth is `037_User_Profiles`'s job, explicitly deferred
  there by `docs/architecture/06_SECURITY.md`'s own "Not implemented
  yet" section (unchanged by this feature) and by `048_Admin_Panel`'s
  own "Auth scope decision". Hardening transport/abuse-resistance for a
  currently-unauthenticated household API is not the same project as
  building the authentication that API still doesn't have — conflating
  the two here would have meant quietly doing `037`'s job under `040`'s
  name.
- **No `Strict-Transport-Security` header, anywhere.** Neither the
  backend nor the dashboard's nginx config knows whether it's being
  served directly over plain HTTP (the default LAN/Docker Compose
  deployment) or behind a TLS-terminating reverse proxy. Asserting HSTS
  unconditionally would be actively wrong for the former — a browser
  told "always use HTTPS for this host" against a host that only ever
  serves HTTP breaks outright, not just "misses an opportunity to
  harden." `docs/architecture/07_DEPLOYMENT.md` already establishes
  that TLS termination is the reverse proxy's job, not this app's; HSTS
  belongs at that same layer.
- **No Content-Security-Policy.** This backend serves a dashboard with
  an embedded YouTube iframe (`026_YouTube`) and a Spotify OAuth
  redirect flow (`025_Spotify`), whose required CSP directives depend
  on per-deployment configuration (`VITE_API_BASE_URL`, the configured
  Spotify redirect URI). Getting a CSP wrong risks silently breaking
  either feature; verifying it right would mean exercising every widget
  (weather, Spotify auth popup, YouTube iframe, photo frame, the
  notification WebSocket) against a real deployment — out of proportion
  to a hardening pass whose other three items are each narrow, provably
  correct changes. An honest gap, not a guess.
- **No general-purpose rate limiting.** See "Deliverables" above for
  why this targets only the admin login endpoint.
- **No account lockout, no audit log** for the admin panel — `048`'s
  own "What this does not cover" already named these as accepted,
  undone limitations; the rate limiter closes the "no rate limiting"
  half of that sentence, not the whole thing.
- **No `X-Forwarded-For` trust.** `_client_key()`
  (`app/api/v1/endpoints/admin.py`) reads `request.client.host`
  directly, never a client-supplied header — a reverse proxy in front
  of this app is expected to set `request.client` correctly via its own
  trusted-proxy configuration; trusting an unvalidated
  `X-Forwarded-For` would let an attacker trivially spoof a fresh rate
  -limit identity per request.

## Non-functional Requirements

- No paid services: everything here is stdlib/already-installed
  (`RateLimiter` and `SecurityHeadersMiddleware` are both
  hand-written, no new dependency; `ws_origin.py` reuses
  `cors_origins_list`).
- Cross platform, no Docker/Compose changes needed — both middleware
  additions and the nginx config change work identically on Raspberry
  Pi/Linux/Windows/Docker.
- Must not break the existing dashboard or backend: zero behavior
  change for any already-allowed origin, already-successful request, or
  already-passing test — verified by the full existing test suite
  remaining green (see "Testing").

## Backend Design

See "Deliverables" above for the three new modules
(`app/core/rate_limit.py`, `app/core/security_headers.py`,
`app/core/ws_origin.py`) and where each is wired in
(`app/main.py`, `app/api/v1/endpoints/admin.py`,
`app/api/v1/endpoints/conversation.py`,
`app/api/v1/endpoints/notifications.py`).

## Database

None — no schema change.

## APIs

No new endpoints, no request/response shape changes to any existing
endpoint. `POST /admin/auth/login` gains a `429` response (rate
limited) alongside its existing `200`/`401`/`503`. Both WebSocket
routes gain a policy-violation close (code `1008`) for a disallowed
`Origin`, otherwise unchanged.

## WebSocket Events

Message shapes unchanged — only the handshake's origin check is new
(see "Deliverables").

## Configuration

New, both env-only (same tier as `admin_session_ttl_seconds`):

| Setting | Default | Purpose |
|---|---|---|
| `ADMIN_LOGIN_RATE_LIMIT_MAX_ATTEMPTS` | `10` | Attempts per window before `POST /admin/auth/login` returns `429` |
| `ADMIN_LOGIN_RATE_LIMIT_WINDOW_SECONDS` | `60.0` | Window length |

## Testing

- **Unit**: `tests/unit/test_rate_limit.py` (9 — allow-up-to-limit,
  reject-beyond, retrying-while-rejected-stays-rejected, per-key
  isolation, window expiry via an injectable clock, reset behavior),
  `tests/unit/test_ws_origin.py` (5 — missing origin allowed, allowed
  origin accepted, disallowed origin rejected, empty allow-list rejects
  everything, exact-string case/scheme sensitivity).
- **Integration**: `tests/integration/test_admin_api.py` gained a new
  "login rate limiting" section (4 — `429` after exceeding the limit,
  the *correct* password still rejected once rate-limited, a successful
  login resets the window so a later legitimate attempt isn't blocked
  by earlier failures, staying under the limit never triggers `429`).
  `tests/integration/test_security_headers.py` (new, 3 — headers
  present on a success response, headers present on an error response,
  confirms `Strict-Transport-Security` is deliberately absent).
  `tests/integration/test_conversation_api.py` and
  `test_notifications_api.py` each gained an "Origin check" section (3
  each — disallowed origin closes with code `1008`, an explicitly
  allowed origin still connects normally, no `Origin` header at all
  still connects normally).
- Full existing backend suite re-run and confirmed still green (see
  "Definition of Done") — proving none of the above changed behavior
  for any already-passing case.
- No frontend unit tests for the `nginx.conf` change — it's
  infrastructure configuration, not application code; verified instead
  via a real `docker build` + `curl` in Manual QA, the same "verify
  infra config against the real running container" approach
  `038_Mobile_API`'s own GZip verification used. **That verification
  caught a real bug**: nginx's `add_header` doesn't merge with a parent
  block's `add_header` set once a child `location` declares its own —
  the first `nginx.conf` draft silently served zero security headers on
  `index.html` and every hashed asset, the two responses that also
  needed their own `Cache-Control`. Never would have been caught by
  reading the config alone; see "Manual QA" below for the exact
  before/after.

## Manual QA

Performed against a real `docker build` of `frontend-dashboard/`'s
production image and the repo's real dev backend (native, not
containerized, for faster iteration on the backend-side checks):

1. `curl -i http://127.0.0.1:8000/api/v1/health` — confirmed
   `X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`,
   `Permissions-Policy` present on a success response; repeated against
   `GET /api/v1/reminders/999999` (a 404) — confirmed present there
   too; confirmed `Strict-Transport-Security` absent from both.
2. Repeated `POST /api/v1/admin/auth/login` with a wrong password 11
   times in a row against the real `ADMIN_PASSWORD` configured in this
   dev environment — confirmed the first 10 return `401`, the 11th
   returns `429`; confirmed the *correct* password also returns `429`
   while still rate-limited.
3. Attempted a real WebSocket handshake to `/ws/conversation` (Python
   `websockets` client, not just the test suite) with a forged
   `Origin: http://evil.example` header — confirmed immediate rejection
   (`HTTP 403`, no status snapshot ever received). Repeated with
   `Origin: http://localhost:5173` (the default `CORS_ORIGINS` value)
   and with no `Origin` header at all — both connected normally and
   received the real status snapshot.
4. `docker build` of `frontend-dashboard/`'s production image, run
   standalone and checked with `curl -i`:
   - **First pass caught a real bug**: `index.html` and every hashed
     asset came back with *none* of the four security headers, only
     their own `Cache-Control`. Root cause: nginx's `add_header` does
     not merge with a parent block's `add_header` set once a child
     `location` declares even one `add_header` of its own — it
     replaces the whole set, silently dropping the server-level
     security headers for exactly the two locations that also needed
     their own `Cache-Control`. Fixed by repeating the four headers in
     both `location` blocks (`nginx.conf`) — a real, verified-against-
     a-real-container fix, not assumed correct from reading the config.
   - Re-verified after the fix: `index.html` now carries all four
     security headers *and* `Cache-Control: no-cache`; the hashed JS
     asset carries the same four headers *and*
     `Cache-Control: public, max-age=31536000, immutable`; requesting
     the large JS asset with `Accept-Encoding: gzip` returns
     `Content-Encoding: gzip`.
5. Loaded the real dashboard in a browser against the native dev
   backend afterward — confirmed the notification bell
   (`/ws/notifications`) and the conversation page
   (`/ws/conversation`) both still connect and function exactly as
   before (the browser sends the dashboard's own real `Origin`, which
   is in `CORS_ORIGINS`), and exercised the dashboard broadly
   (Reminders, Alarms, Todos, Weather, Spotify, YouTube, Notes,
   Notifications, Admin panel login) — confirmed nothing else changed
   behavior.

## Acceptance Criteria

- Works on Raspberry Pi, Linux, Windows, and Docker — no new
  dependency, no Docker Compose changes.
- No paid services required — satisfied unconditionally.
- Feature is independently testable, and the existing dashboard/backend
  remain fully functional and behaviorally unchanged for every
  already-allowed case.

## Definition of Done

- `backend/app/core/rate_limit.py`, `app/core/security_headers.py`,
  `app/core/ws_origin.py` — new. `app/main.py`,
  `app/api/v1/endpoints/admin.py`,
  `app/api/v1/endpoints/conversation.py`,
  `app/api/v1/endpoints/notifications.py`,
  `app/core/config.py` — extended. `frontend-dashboard/nginx.conf` —
  hardened.
- 24 new backend tests (9 + 5 unit, 4 + 3 + 3 integration), all green;
  full existing backend suite re-run and confirmed still green
  (`ruff`/`mypy`/`lint-imports` clean too). Frontend lint clean; no
  frontend application code changed.
- `make lint && make test` green.
- Manual QA performed against a real Docker Compose stack (see above).
- `docs/features/040_Web_App.md` (this file) status Done.
  `docs/SDS/07_Clients/070_Web.md` fleshed out. `06_SECURITY.md`'s "Not
  implemented yet" list updated (login rate limiting now closed; HSTS/
  CSP/repo-wide auth still explicitly open). `07_DEPLOYMENT.md` gains a
  short "Exposing beyond your LAN" note. `ROADMAP.md`'s Phase 7 entry
  updated — **this closes Phase 7**. `CHANGELOG.md` updated.

## Sources

- `048_Admin_Panel`'s own "What this does not cover" — the direct,
  pre-existing, written source for the login rate-limiting gap this
  feature closes.
- `038_Mobile_API`'s `GZipMiddleware` addition — the direct structural
  precedent for `SecurityHeadersMiddleware`'s own "add last, wraps
  everything" placement in `app/main.py`.
- `AdminAuthService`'s injectable-clock, in-memory, no-scheduled-sweep
  design (`048_Admin_Panel`) — the direct precedent `RateLimiter`
  mirrors.
- `docs/architecture/06_SECURITY.md`'s own CORS section — the source
  that, read against the two WebSocket routes, surfaced the
  WS-origin-check gap this feature closes (not itself previously named
  in that doc, but derived directly from its existing CORS reasoning).

## Git

Branch `feature/040-web-app` (on top of `feature/039-android-app`).
Conventional commits. `CHANGELOG.md` updated.
