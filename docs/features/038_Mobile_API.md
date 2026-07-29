# 038 Mobile API

## Status: Done

Reviews the entire existing REST/WebSocket surface for mobile-specific
needs — an auth/session model that works for a native client, a
push-notification hook point, and payload size for constrained
connections — and extends it accordingly. **This is the contract
`039_Android_App`/`040_Web_App` will consume; it does not itself build
either client**, and deliberately does not resolve `039`'s own
still-open native-vs-React-Native framework decision. First Phase 7
(Clients) feature.

## Precondition check

The brief's own precondition: `frontend-mobile/`'s framework is still
undecided, and that decision belongs to `039_Android_App`, not here —
confirmed by reading that feature's own placeholder `README.md` and
`docs/SDS/07_Clients/071_Android.md` (both still unfilled stubs; no
framework choice recorded anywhere in the repo). Nothing in this
feature assumes or nudges toward either answer — see "Casing/client-
generation decision" below for the one place that choice actually
matters (and where I deliberately left it open rather than guessing).

## Review of the existing surface

Read every REST endpoint module and both WebSocket routes
(`/ws/conversation`, `/ws/notifications`) before making any change.
Findings:

- **Auth**: `048_Admin_Panel`'s cookie-based `AdminAuthService` session
  is the *only* authentication anywhere in this app. A browser's
  `HttpOnly` cookie jar is exactly wrong for a native mobile client —
  it can't reliably persist across app launches the way a browser
  does, and many native HTTP clients don't handle `Set-Cookie`/cookie
  jars the same way a browser's `fetch` does. Every other endpoint is
  unauthenticated, matching this app's household-wide, no-per-user
  model — there is no other auth surface to extend.
- **Push notifications**: `029_Notifications` delivers only via a
  WebSocket a client must keep open — fine for a browser tab, a poor
  fit for a mobile app that isn't always foregrounded. No device-token
  registry existed for a future push-delivery feature to read from.
- **Payload size**: every response is a small, uncompressed JSON body.
  List endpoints for household-scale data (reminders/todos/notes/
  shopping/alarms) have no natural size problem at real usage scale —
  adding pagination there would be solving a problem that doesn't
  exist (see "Scope decision" below). The one universal, real lever
  with zero per-endpoint cost: response compression, which nothing in
  this app enabled.

## Scope

- **Auth/session model**: `require_admin_session`
  (`app/api/v1/deps.py`) now accepts a session id from either the
  existing cookie or a new `Authorization: Bearer <token>` header;
  `POST /admin/auth/login`'s response body now also returns the raw
  session id (`session_token`) for a client that stores it itself.
  One `AdminAuthService` session, two transports — not a second auth
  system.
- **Push-notification hook point**: `POST`/`DELETE /api/v1/notifications/devices`
  — a push-token registry (`push_devices`, the tenth table). Registry
  only: no code anywhere sends an actual push notification yet (no
  FCM/APNs integration exists) — this is the "honest stub" `NotificationSink`
  Protocol has always been missing a mobile implementation of, the
  same discipline `017_Reminders`'s `LoggingNotificationSink` used.
- **Payload size**: `GZipMiddleware` (`app/main.py`) transparently
  compresses every response above a 500-byte threshold. Zero
  per-endpoint changes, zero client-side changes — every existing
  client (dashboard included) already sends `Accept-Encoding: gzip`.
- **Casing/client-generation decision**: resolved, documented below —
  keep `snake_case`, no generated client yet.
- Unit + integration tests for every addition above, including the
  bearer-token auth path exercised the same way `048_Admin_Panel`'s
  own cookie-based auth-bypass suite was.

## Non-goals (Scope decision)

- **No pagination on reminders/todos/notes/shopping/alarms.** Reviewed
  explicitly per the brief's "payload size" instruction — these are
  household-scale lists (a few dozen items at most in real use), and
  `notifications` already has a real bound
  (`NOTIFICATION_HISTORY_LIMIT`, pruned on write). Adding pagination
  to lists that are already small would be solving a problem that
  doesn't exist, against this codebase's own standing "don't add
  features for hypothetical future requirements" discipline.
- **No actual push delivery** (FCM/APNs integration, a real
  `PushNotificationSink` implementation). The registry this feature
  ships is the honest, bounded piece of that future work; wiring an
  actual push provider is out of scope — "do not implement future
  features."
- **No `039_Android_App`/`040_Web_App` client code.** This feature
  defines the contract those features will consume; building either
  client is explicitly their own scope, not this one's.
- **No repo-wide authentication.** Extending `048`'s existing session
  mechanism to a second transport is not the same as building
  `037_User_Profiles`'s eventual multi-user system — every endpoint
  other than `/admin/*` remains exactly as unauthenticated as before.

## Casing/client-generation decision

Resolves `DEPENDENCY_GRAPH.md`'s long-standing "revisit once a second
client exists" note (also referenced from
`docs/architecture/02_REPOSITORY_STRUCTURE.md` and
`BACKLOG.md`'s "Code-level cleanups").

### Decision: keep `snake_case` JSON; do not introduce a generated/transformed TypeScript client yet

- **No second client exists yet, and `039`'s framework is
  undecided.** A generated *TypeScript* client (via `openapi-typescript`,
  `orval`, or similar) only pays off if `039_Android_App` turns out to
  be React Native. If it's native (Swift/Kotlin), a TypeScript client
  is irrelevant to it — this codebase would have built and maintained
  tooling for a client that never consumes it. Deciding the casing/
  codegen question by guessing `039`'s framework would be exactly the
  "drift into an implementation choice" the brief explicitly warned
  against.
- **Nothing is blocking this later.** Every REST endpoint already has
  a real Pydantic `response_model` (per
  `docs/architecture/04_API_GUIDELINES.md`), so FastAPI's
  auto-generated `/openapi.json` is already a complete, accurate
  schema — confirmed by inspection, not assumed. A codegen tool could
  point at it today with zero backend changes; there is no "prep work"
  this feature needs to do to unblock that future decision.
  `frontend-dashboard`'s own hand-copied `snake_case` interfaces are
  unaffected either way.
- **The concrete trigger, now written down**: once `039_Android_App`
  is confirmed to use a TypeScript-capable framework (React Native),
  generate a client from `/openapi.json` and move it into `shared/`
  (finally giving that reserved-but-empty directory real content,
  consumed by both `frontend-dashboard` and the mobile app). If `039`
  goes native instead, this decision doesn't need revisiting again —
  hand-copied `snake_case` interfaces remain the right, simple choice
  at this app's scale.

See `DEPENDENCY_GRAPH.md`'s own updated "Cross-package dependency"
section, `docs/architecture/02_REPOSITORY_STRUCTURE.md`'s updated
naming-consistency note, and `BACKLOG.md`'s updated item for the same
decision recorded at each of its prior "revisit here" pointers.

## Non-functional Requirements

- Cross platform: no new native dependency (`GZipMiddleware` is
  Starlette's own, already installed transitively via FastAPI;
  `secrets`/`hmac` used by the auth extension are stdlib).
- No paid services: a device-token registry with no push provider
  wired up needs none; nothing here requires FCM/APNs credentials.
- Must not break the existing dashboard client — verified: every
  existing endpoint's request/response shape is unchanged, the cookie
  flow works exactly as before (bearer token is a pure addition, not a
  replacement), and the dashboard already sends
  `Accept-Encoding: gzip` (every browser does) so GZip compression is
  transparent to it.

## Backend Design

- `app/domain/push_devices.py`: `PushPlatform` (`StrEnum`, `ios`/
  `android`), `PushDevice` — pure contract, `push_token` as the
  natural key.
- `app/repositories/push_device_repository.py`: `register` (upsert by
  token), `unregister`, `get_all` — mirrors
  `context_memory_repository.py`'s own natural-key shape.
- `app/services/push_device_service.py`: `PushDeviceService` —
  validates `push_token` (`validate_short_text`, shared with every
  other short-text field in this app).
- `app/api/v1/endpoints/notifications.py`: `POST`/`DELETE /notifications/devices`,
  registered *before* the pre-existing `/{notification_id}` routes
  (FastAPI matches in registration order — a literal path segment
  must come before a same-position path parameter or it gets
  swallowed; caught by a real integration-test failure during
  development, not assumed).
- `app/api/v1/deps.py`: `extract_bearer_token` (public helper, shared
  by `require_admin_session` and every `admin.py` auth endpoint) and
  `require_admin_session`'s extended cookie-or-header check.
- `app/api/v1/endpoints/admin.py`: `POST /admin/auth/login`'s response
  gained `session_token`; `GET /admin/auth/status` and
  `POST /admin/auth/logout` also accept the bearer header now.
- `app/main.py`: `GZipMiddleware` added after `CORSMiddleware`
  (Starlette applies the most-recently-added middleware outermost, so
  CORS headers are already set by the time GZip compresses the
  response).

## Database

`push_devices` — the tenth real table (migration `0010`), `push_token`
as primary key (String(500)), `platform` (String(16)), `created_at`.
No `updated_at`: re-registering only ever changes `platform`, and
`created_at` deliberately doesn't move on re-registration (verified by
a dedicated test) — a device's registration is the same record across
token rotations at the app level, even though the SQL row was upserted
in place.

## APIs

| Method | Path | Body/Header | Response | Notes |
|---|---|---|---|---|
| `POST` | `/api/v1/notifications/devices` | `{"push_token": str, "platform": "ios"\|"android"}` | `PushDeviceResponse` | `201`. `422` for a blank/overlong token or an unknown platform. Idempotent upsert by token. |
| `DELETE` | `/api/v1/notifications/devices` | `?push_token=` | `204` | Idempotent — `204` even if the token was never registered. |
| `POST` | `/api/v1/admin/auth/login` | *(unchanged request)* | now also `{"session_token": str}` | Existing cookie behavior unchanged. |
| `GET` | `/api/v1/admin/auth/status`, `GET /api/v1/admin/overview`, `POST /api/v1/admin/auth/logout` | now also accept `Authorization: Bearer <session_token>` | *(unchanged)* | Cookie still works exactly as before; this is an additional transport, not a replacement. |

Every other endpoint in the app is textually unchanged by this
feature.

## WebSocket Events

Unchanged — `/ws/conversation` and `/ws/notifications` keep their
existing server-push-only shape. A mobile client wanting live
notification updates without keeping a socket open is exactly what
the new device registry exists to eventually support (once a real
push sink is built) — this feature doesn't change either socket
itself.

## Configuration

None new — `GZipMiddleware`'s `minimum_size=500` is a code constant,
not an env-configurable setting (matching this codebase's own bar for
"does this actually need to vary by deployment," which a fixed
compression threshold doesn't).

## Testing

- **Unit**: `test_deps.py` (9 — `extract_bearer_token`'s scheme-name
  case-insensitivity, missing/malformed/blank-token handling),
  `test_push_device_repository.py` (8 — register/upsert/`created_at`-
  preserved-across-re-registration/unregister/list, natural-key
  shape), `test_push_device_service.py` (9 — validation matrix,
  upsert-not-duplicate).
- **Integration**: `test_push_devices_api.py` (7 — register/
  unregister happy paths, `422` for a bad platform/blank token,
  upsert-not-duplicate through the real HTTP layer, idempotent
  unregister, OpenAPI schema coverage), `test_gzip_compression.py` (3
  — a large response is compressed, a response below the threshold
  isn't, a client that doesn't accept gzip gets an uncompressed
  response), `test_admin_api.py` gained 6 new bearer-token tests
  (successful auth via header with no cookie at all, status via
  bearer alone, an invalid bearer token rejected with `401`, a
  malformed `Authorization` header — right token wrong scheme —
  rejected, logging out via the header invalidating the *same*
  session the cookie would also see) plus a body/cookie-consistency
  check (`session_token` in the login response matches the cookie's
  own value).
- **A real, unrelated bug was caught and fixed during this pass**:
  three pre-existing `test_admin_api.py` tests silently assumed the
  bare `client` fixture starts with no admin password configured —
  true only if the developer's own local `.env` happens not to set
  `ADMIN_PASSWORD`. Made hermetic by explicitly installing an
  unconfigured `AdminAuthService` in each, the same fix
  `035_File_Manager` needed for its own "unconfigured by default"
  assumption; no change to `tests/conftest.py` itself, and no change
  to anyone's local `.env`.

## Manual QA

1. `POST /api/v1/notifications/devices` with a real-shaped token —
   confirm `201` and the response echoes the token/platform.
2. Register the same token again with a different platform — confirm
   `201`, and that a follow-up `DELETE` still only removes one row
   (verified via the repository's own `get_all()` in a Python shell
   against the same DB).
3. `DELETE /api/v1/notifications/devices?push_token=` for a token that
   was never registered — confirm `204`, not `404`.
4. `POST /admin/auth/login` with a real `ADMIN_PASSWORD` configured —
   confirm the response body now includes `session_token`, and that
   it matches the `chintu_admin_session` cookie value.
5. Call `GET /admin/overview` with **only** the bearer header (cookie
   jar cleared) — confirm `200`. Call it with a garbage bearer token —
   confirm `401`. Call it with the right token but `Basic` scheme
   instead of `Bearer` — confirm `401`.
6. `POST /admin/auth/logout` via the bearer header — confirm a
   follow-up request using the (still-present) cookie is now also
   `401`, proving one session, two transports.
7. `GET /openapi.json` with `Accept-Encoding: gzip` — confirm
   `Content-Encoding: gzip` in the response headers. Request
   `GET /api/v1/health` (a tiny response) the same way — confirm it's
   *not* compressed (below `minimum_size`).
8. Load the real dashboard in a browser after all of the above —
   confirm every existing widget still works exactly as before (the
   browser already sends `Accept-Encoding: gzip` automatically, so
   this also exercises the compression path end-to-end for a real
   client, not just curl).

Performed against the repo's real dev backend. All eight steps
confirmed the expected behavior; step 8 confirmed the dashboard client
genuinely wasn't broken by any of this feature's changes, not just
that its own test suite still passes.

## Acceptance Criteria

- Works on Raspberry Pi, Linux, Windows, and Docker.
- No paid services required — satisfied unconditionally.
- Feature is independently testable, and the dashboard client remains
  fully functional and unmodified by this feature.

## Definition of Done

- `backend/app/domain/push_devices.py`,
  `app/repositories/push_device_repository.py`,
  `app/services/push_device_service.py`,
  `app/db/models.py` (`PushDeviceModel`, tenth table),
  `alembic/versions/0010_create_push_devices_table.py`,
  `app/api/v1/endpoints/notifications.py` (two new routes, correctly
  ordered before the existing `/{notification_id}` ones),
  `app/api/v1/deps.py` (`extract_bearer_token`,
  `require_admin_session` extended,
  `get_push_device_service`), `app/api/v1/endpoints/admin.py`
  (`session_token` in the login response; bearer-token support on
  status/overview/logout), `app/main.py` (`GZipMiddleware`).
- Backend tests: `test_deps.py`, `test_push_device_repository.py`,
  `test_push_device_service.py` (unit), `test_push_devices_api.py`,
  `test_gzip_compression.py`, extended `test_admin_api.py`
  (integration) — 42 new tests, plus 3 pre-existing tests repaired for
  environment-hermeticity (see "Testing" above); full suite green
  (see `make lint && make test` results below).
- `make lint && make test` green (backend `ruff`/`mypy`/`import-linter`;
  frontend `eslint`/`tsc`; both test suites) — frontend suite run
  specifically to confirm the dashboard client needed zero changes and
  still passes unmodified.
- Manual QA performed against a real backend, confirming the dashboard
  client still works end-to-end after every change in this feature.
- `docs/SDS/02_Backend/021_API.md` fleshed out.
  `docs/architecture/04_API_GUIDELINES.md` gained a new "Mobile-
  oriented conventions" section. `DEPENDENCY_GRAPH.md`,
  `docs/architecture/02_REPOSITORY_STRUCTURE.md`, and `BACKLOG.md`
  each updated at their own "revisit the casing/codegen question"
  pointer, all resolving to the same decision. `ROADMAP.md`'s Phase 7
  entry updated. `CHANGELOG.md` updated.

## Sources

- `017_Reminders`'s "define the interface, ship an honest stub"
  discipline (`LoggingNotificationSink`) — the direct precedent for
  this feature's own push-device registry shipping with no real push
  delivery behind it yet.
- `048_Admin_Panel`'s "Auth scope decision" — the direct structural
  template for this feature's own "extend the existing session
  mechanism, don't fork a second auth system" reasoning, and its own
  precedent of raising an architecture-scope question explicitly
  rather than assuming an answer (mirrored here for the casing/
  codegen decision, and for declining to guess `039`'s framework).
- `035_File_Manager`'s environment-leakage fix (a developer's own
  local `.env` breaking an "unconfigured by default" test) — the
  direct precedent recognized and reapplied to `048_Admin_Panel`'s own
  three affected tests during this pass.

## Git

Branch `feature/038-mobile-api` (on top of `feature/048-admin-panel`).
Conventional commits. `CHANGELOG.md` updated.
