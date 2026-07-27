# 025 Spotify

## Status: Done

Playback control and status via a user's own Spotify account (OAuth
Authorization Code flow), surfaced on the Dashboard and configured from
Settings. Third Phase 5 (Media & Info) feature, after `024_News`.

## Precondition check (reuse `023_Weather`'s secrets storage)

The brief's precondition: reuse `023_Weather`'s secrets storage for
OAuth tokens. **It does, and needs it more than any prior Phase 5
feature has.** This is the app's first real OAuth integration — unlike
`022_Google_Calendar`'s deliberately non-OAuth "secret address" feed or
`023_Weather`'s single static API key, Spotify's Authorization Code flow
involves *three* distinct credentials, all genuine secrets, all stored
via `backend/app/services/secrets_service.py`'s `SecretsService`
(`docs/architecture/06_SECURITY.md`'s "Secrets management" section),
never a plain Setting:

- `spotify_client_id` / `spotify_client_secret` — the user's own Spotify
  Developer Dashboard app registration (see "Provider decision" below
  for why this must be the *user's own* app, not one this project ships).
- `spotify_refresh_token` — obtained by completing the OAuth handshake
  once against the user's own Spotify account; the durable "connected"
  signal. No access token is ever persisted (see "Design decisions"
  below) — every playback call re-derives one fresh via
  `refresh_access_token()`, the same "no caching, refetch every time"
  simplicity `023_Weather`/`024_News` already established for their own
  fetches, extended here to cover token refresh too.

No new Setting was introduced for this feature (unlike `weather_location`/
`news_feed_url`) — every piece of configuration here is either a Secret
(above) or an env-only deployment constant (`SPOTIFY_REDIRECT_URI`,
`SPOTIFY_FRONTEND_REDIRECT_URL`; see "Configuration"), never a
per-household preference a Setting would represent.

## Provider decision — and a genuinely important platform constraint

**Spotify's own Web API is the only realistic choice** — there is no
alternative "playback control for a user's own streaming account" API to
weigh it against; the real design work here was verifying *current*
Spotify platform terms before committing, the same "verify, don't
assume" discipline `023_Weather`/`024_News` already applied to their own
providers. Two facts were checked directly against Spotify's own
developer documentation and a February 2026 policy-change announcement
(not assumed from prior knowledge, since Spotify's developer terms have
changed recently and materially):

1. **Playback *control* (play/pause/next/previous) has always required
   the connected Spotify account to have Premium** — Spotify's own
   `PREMIUM_REQUIRED` error for a Free-tier account. Read-only playback
   *status* (`GET /me/player`) has no such requirement.
2. **As of a February 2026 Spotify policy change, a Developer Dashboard
   app in "Development Mode" — the only mode a self-hosted hobby project
   can realistically use — now also requires its *owner* to have
   Spotify Premium**, and can allow-list at most 5 authenticated Spotify
   accounts. "Extended Quota" (removing that 5-user cap) now requires a
   registered business entity and 250,000+ monthly active users,
   effectively closing that path to a household assistant entirely.

**This is a real constraint of Spotify's own platform, not something
Digital Chintu imposes or charges for.** The brief explicitly anticipated
this framing — "it does not violate the 'no paid services required'
constraint because Digital Chintu itself charges nothing and works
fully without this feature configured" — and that framing holds exactly:
every other feature in this app, and the app itself, requires no paid
service; this one optional integration requires the *user* to bring
their own Spotify Premium account to their own Spotify Developer
Dashboard app, the same "bring your own account/API key" shape
`023_Weather` (an OpenWeatherMap account) and `024_News` (an RSS feed)
already established, just with a stricter upstream requirement than
either of those. Documented here plainly, in both this doc and
`backend/.env.example`'s own comment, so an operator isn't surprised by
it after the fact.

The 5-account Development Mode cap is, incidentally, a good fit rather
than a real limitation for this app's actual deployment shape
(single-household, self-hosted) — nothing here needed to change to
accommodate it, since Digital Chintu has no user-management concept of
its own to reconcile against Spotify's allow-list; a household simply
adds its own Spotify account(s) to that allow-list in Spotify's own
dashboard, outside this app entirely.

## Design decisions

- **No access-token caching.** `backend/app/services/spotify_service.py`'s
  `SpotifyService` calls `refresh_access_token()` before every playback
  operation rather than caching the short-lived access token with its
  own expiry-tracking logic. This is the same "no caching, refetch fresh
  every time" simplicity `WeatherService`/`NewsService` already chose for
  their own external calls, applied here to token refresh as well —
  accepted as fine at household-scale request volumes; revisit only if
  real-world Spotify rate limiting makes it necessary.
- **Refresh-token rotation is not tracked.** Spotify's refresh endpoint
  doesn't always return a new `refresh_token`; when it doesn't, this
  service keeps using the one already stored (Spotify's own guidance).
  When it does return a new one, this version doesn't persist it — an
  accepted simplification for a first version, since Spotify's
  Authorization Code flow (unlike PKCE) doesn't force rotation in
  practice. If a refresh token is ever invalidated server-side, the
  failure surfaces as a friendly "reconnect your account" message and
  the existing OAuth flow is the recovery path — not a dead end.
- **`SpotifyService` is a stateful singleton**, unlike
  `WeatherService`/`NewsService`/`CalendarService` (all stateless
  collaborators holding no per-call state). It holds one short-lived,
  in-memory OAuth `state` nonce between a `GET /spotify/authorize` call
  and the `GET /spotify/callback` call that must present it back —
  mirroring `016_Session_Memory`'s own "in-memory, per-process, single
  default session" precedent: a single-household deployment only ever
  has one in-flight connection attempt at a time, so no more than one
  pending nonce needs to exist.
- **Two separate "disconnect" actions**: `DELETE /spotify/disconnect`
  clears only the connected account's refresh token (keeping the app's
  client ID/secret so reconnecting doesn't require re-entering them);
  `DELETE /spotify/credentials` resets the app registration itself
  (clearing all three secrets, since the connection is dead without the
  app anyway) — mirroring the "revoke one thing vs. reset everything"
  distinction `docs/architecture/06_SECURITY.md` already establishes for
  secrets generally.
- **Playback commands return `204 No Content`, not the updated playback
  state.** Spotify's play/pause/next/previous endpoints are
  eventually-consistent — an immediate `GET /me/player` right after
  calling one of them isn't guaranteed to reflect the change yet — so
  the dashboard widget re-polls `GET /spotify/playback` after a command
  completes (or fails) rather than trusting a value returned inline with
  the command itself, which would risk being stale or misleading.

## Objective

Give the assistant real playback control/status against a user's own
Spotify account, fully optional and fully disableable, degrading cleanly
to "not configured" everywhere else in the app when unconfigured or
unauthorized.

## Scope

- OAuth Authorization Code flow: `GET /api/v1/spotify/authorize` (builds
  Spotify's consent URL), `GET /api/v1/spotify/callback` (Spotify's own
  redirect target — exchanges the code, stores the refresh token,
  redirects the browser back to the dashboard's Settings page).
- Credential management: `PUT`/`DELETE /api/v1/spotify/credentials` (the
  app's own client ID/secret), `DELETE /api/v1/spotify/disconnect`
  (unlink the connected account only).
- Playback status/control: `GET /api/v1/spotify/playback`,
  `POST /api/v1/spotify/playback/{play,pause,next,previous}`.
- A real Dashboard `SpotifyWidget` (current track, artist, album art,
  play/pause/skip controls) and a Settings-page section (client ID/
  secret fields, Connect/Disconnect).

## User Stories

- As a user, I register my own free Spotify Developer Dashboard app,
  paste its client ID/secret into Settings, click "Connect Spotify," and
  approve access on Spotify's own consent screen.
- As a user, I see what's currently playing on the Dashboard and can
  play/pause/skip without leaving it.
- As a user who hasn't configured Spotify, the Dashboard tile shows a
  friendly hint, and every other feature works exactly as before.
- As a user, I can disconnect my account (or fully reset the app
  registration) at any time, and nothing about this feature is
  irreversible or hard to undo.
- As a developer, every test runs against a fake `SpotifyProvider` —
  never a live Spotify API call, and never a real OAuth redirect.

## Functional Requirements

1. `app/domain/spotify.py` — `PlaybackState`, `SpotifyTokens`,
   `SpotifyProviderError` and two specific subclasses
   (`SpotifyNoActiveDeviceError`, `SpotifyPremiumRequiredError`) plus
   `SpotifyAuthError`, `SpotifyProvider` (Protocol).
2. `app/core/spotify/spotify_provider.py` — `SpotifyApiProvider`: talks to
   Spotify's Accounts service (`accounts.spotify.com/authorize`,
   `/api/token`) and Web API (`api.spotify.com/v1/me/player*`), `httpx`
   with an injectable `transport` for tests.
3. `app/services/spotify_service.py` — `SpotifyService`/
   `SpotifyUnavailable`: the OAuth state-nonce handshake, playback
   status/control, all fail-soft.
4. `GET`/`PUT`/`DELETE /api/v1/spotify/credentials`,
   `GET /api/v1/spotify/status`, `GET /api/v1/spotify/authorize`,
   `GET /api/v1/spotify/callback` (redirect, not JSON),
   `DELETE /api/v1/spotify/disconnect`, `GET /api/v1/spotify/playback`,
   `POST /api/v1/spotify/playback/{play,pause,next,previous}`.
5. `frontend-dashboard/src/components/dashboard/SpotifyWidget.tsx` — a
   real Dashboard widget, distinct from the pre-existing `NowPlayingTile`
   (an explicit `028_Media_Controller` placeholder, out of this
   feature's scope — left untouched).
6. Settings page: a Spotify section (client ID/secret fields,
   configured/connected status, Connect/Disconnect).

## Non-goals

- **No library/playlist/search scopes** — only
  `user-read-playback-state`, `user-modify-playback-state`, and
  `user-read-currently-playing`; "playback control/status" was the
  brief's own scope, not a full Spotify client.
- **No multi-account support** — one connected account per deployment,
  the same household-wide, no-per-user-scoping limitation every prior
  Setting/Secret in this app already accepts.
- **No voice intents for Spotify** ("play some music") — not asked for
  in this brief's scope, same non-goal `024_News` declared for itself.
- **No access-token caching or refresh-token rotation tracking** — see
  "Design decisions" above.
- **`NowPlayingTile`/`028_Media_Controller` untouched** — that tile is an
  explicit placeholder for a *different*, more general future feature
  (a unified media controller across sources); this feature adds its own
  tile rather than repurposing that one.

## Non-functional Requirements

- Cross platform: `httpx` already proven cross-platform via
  `022_Google_Calendar`/`023_Weather`/`024_News`/`034_Search`. No native
  dependency. Works on Raspberry Pi, Linux, Windows, and Docker
  unmodified.
- No paid services required *from Digital Chintu* — satisfied
  unconditionally; the app itself charges nothing and works fully with
  this feature unconfigured. Spotify's own platform requirements
  (Premium for the app owner and for playback control) are the user's
  relationship with a third party, exactly like `023_Weather`'s
  OpenWeatherMap account — see "Provider decision" for the full,
  verified reasoning.
- Fully optional/disableable: unconfigured (no client credentials) or
  unauthorized (no connected account) both degrade to a friendly
  "not configured"/"not connected" message everywhere this feature
  surfaces, never an unhandled exception.
- Fails soft: a missing active device, a non-Premium account attempting
  playback control, an invalid/revoked token, and a generic network/API
  failure are each caught and turned into a friendly message via a
  single `SpotifyUnavailable` — `docs/features/025_Spotify.md`'s own
  domain layer distinguishes them internally (`SpotifyNoActiveDeviceError`/
  `SpotifyPremiumRequiredError`/`SpotifyAuthError`) so the *message* can
  be specific, even though the HTTP status is uniformly `503`.
- Core functionality unaffected when disabled: verified against a real
  running backend that every other feature (Todo, Shopping List, Notes,
  Reminders, Alarms, Calendar, Weather, News, Settings, health) works
  identically whether Spotify is configured or not.

## UI

- Dark mode / light mode: yes, same Tailwind `dark:` conventions as
  every other widget.
- Glassmorphism: yes, via the shared `WidgetCard`/`Card` shell.
- Responsive: yes, same dashboard grid as every other widget.
- Accessibility: play/pause/skip controls are real `<button>` elements
  with explicit `aria-label`s (not icon-only with no accessible name);
  album art has an empty `alt=""` (decorative, track name/artist convey
  the same information as text) with a placeholder icon shown when no
  art URL is available.

## Backend Design

- `app/domain/spotify.py`: pure contract, no dependency on the rest of
  the app.
- `app/core/spotify/spotify_provider.py`: the concrete adapter — the
  only module that talks to Spotify's Accounts/Web API endpoints
  directly.
- `app/services/spotify_service.py`: the OAuth handshake + playback
  orchestration, the one stateful singleton among this phase's services
  (see "Design decisions").
- `app/api/v1/endpoints/spotify.py`: status/credentials/authorize/
  callback/disconnect/playback endpoints, reusing
  `app/api/v1/deps.py`'s existing `get_secrets_service` — no new
  dependency function was needed.
- `app/main.py`: constructs one `SpotifyService` (wrapping one
  `SpotifyApiProvider`) once at startup, stored on `app.state` — same
  "construct the collaborator once, resolve DB/Secret-backed inputs
  fresh per request" split every other Phase 5 feature already
  established, adapted for the one genuinely stateful piece (the OAuth
  nonce) living inside that singleton rather than outside it.

## Database

None — every credential is a Secret in the existing `secrets` table (no
new table, no migration); there is no new Setting either (see
"Precondition check").

## APIs

| Method | Path | Body | Response | Notes |
|---|---|---|---|---|
| `GET` | `/api/v1/spotify/status` | — | `{"configured": bool, "connected": bool}` | `configured` = client ID/secret stored; `connected` = refresh token stored. Neither is a live check. |
| `PUT` | `/api/v1/spotify/credentials` | `{"client_id", "client_secret"}` | `{"configured": true}` | `503` if secret storage unavailable. |
| `DELETE` | `/api/v1/spotify/credentials` | — | `204` | Clears all three secrets (client ID, secret, refresh token). Idempotent. |
| `GET` | `/api/v1/spotify/authorize` | — | `{"authorize_url": str}` | `503` if not configured. |
| `GET` | `/api/v1/spotify/callback` | `?code&state` (or `?error`) | `302`/`307` redirect | Spotify's own redirect target — never JSON. Redirects to the dashboard's Settings page with `?spotify=connected` or `?spotify=error`. |
| `DELETE` | `/api/v1/spotify/disconnect` | — | `204` | Clears only the refresh token. Idempotent. |
| `GET` | `/api/v1/spotify/playback` | — | `PlaybackState` or `null` | `null` = connected, nothing playing. `503` if unavailable. |
| `POST` | `/api/v1/spotify/playback/play` | — | `204` | `503` on failure (no active device, Premium required, auth error, generic). |
| `POST` | `/api/v1/spotify/playback/pause` | — | `204` | Same failure modes as `play`. |
| `POST` | `/api/v1/spotify/playback/next` | — | `204` | Same failure modes as `play`. |
| `POST` | `/api/v1/spotify/playback/previous` | — | `204` | Same failure modes as `play`. |

## WebSocket Events

None — request/response only, same as every prior Phase 5 feature.

## Configuration

- `spotify_client_id` / `spotify_client_secret` / `spotify_refresh_token`
  — Secrets (`SecretsService`), not env vars, not Settings. Set via
  `PUT /api/v1/spotify/credentials` and the OAuth handshake respectively.
- `SPOTIFY_REDIRECT_URI` (env-only, unset by default) — must exactly
  match the redirect URI registered in the user's Spotify Developer
  Dashboard app. Unset means the OAuth handshake can't start.
- `SPOTIFY_FRONTEND_REDIRECT_URL` (env-only, default
  `http://localhost:5173/settings`) — where the backend sends the
  browser back to once the handshake completes.
- `SPOTIFY_TIMEOUT_SECONDS` (env-only, default 10.0, 1.0-30.0) — HTTP
  request timeout, the same tier as `weather_timeout_seconds`/
  `news_timeout_seconds`.

## Testing

- **Unit**: `test_spotify_provider.py` (20 tests — authorize URL
  construction, code exchange/refresh token requests including Basic
  auth header + form body, 400/401 → `SpotifyAuthError`, network/
  malformed-JSON failures, playback parsing for a full track/an active
  device with nothing loaded/204-no-device, 404 →
  `SpotifyNoActiveDeviceError`, 403 → `SpotifyPremiumRequiredError`, 401
  → `SpotifyAuthError` on every endpoint), `test_spotify_service.py` (19
  tests — a `_FakeProvider` with independent refresh/exchange/command
  failure injection, the OAuth state-nonce handshake including
  mismatched/expired/single-use state, playback status/control
  delegation, distinct friendly messages per failure mode). Frontend:
  `SpotifyWidget.test.tsx` (7 tests — title, unconfigured hint, idle
  state, current track display, play→pause toggle triggering a POST +
  refetch, next/previous track commands, generic load error).
- **Integration**: `test_spotify_api.py` (24 tests — status, credential
  set/delete/idempotency, authorize 503s (missing credentials/redirect
  URI) and success, callback error/missing-state/mismatched-state/success
  redirects, a full authorize→callback handshake persisting the refresh
  token, disconnect vs. full credential reset, playback status
  (including the connected-but-idle `null` case) and all four control
  commands including a friendly no-active-device 503, OpenAPI schema
  coverage) — mirrors `test_calendar_api.py`'s/`test_weather_api.py`'s
  exact fake-provider-on-`app.state` pattern. Frontend: `DashboardPage.
  test.tsx`/`App.test.tsx` (extended with a URL-aware `/spotify/playback`
  and `/spotify/status` stub and a Spotify-widget-renders assertion),
  `SettingsPage.test.tsx` (extended — status display across all three
  configured/connected states, credential save via its own endpoint not
  the settings PATCH, Connect/Disconnect buttons; the whole file's fetch
  mocking was converted from call-order-based `mockResolvedValueOnce`
  chains to URL/method-aware dispatch, since `SpotifySettingsSection`'s
  own mount-time status fetch would otherwise shift every subsequent
  call's position — the same reason the pre-existing weather-api-key
  tests already used URL-aware dispatch for themselves).
- **E2E**: not added — no live Spotify API call or real OAuth redirect in
  any automated test, consistent with every prior Phase 5 feature's own
  choice.

## Manual QA

1. With Spotify unconfigured, load the Dashboard — confirm the Spotify
   tile shows the "isn't connected" hint, and every other widget
   (Reminders, Alarms, To-do, Shopping list, Notes, Calendar, Weather,
   News) works normally.
2. Check `GET /api/v1/spotify/status` directly — confirm
   `{"configured": false, "connected": false}`.
3. Check `GET /api/v1/spotify/playback` directly — confirm a `503` with
   a friendly `detail` message, not a stack trace.
4. Attempt `GET /api/v1/spotify/authorize` with nothing configured —
   confirm `503`.
5. Set client ID/secret via the Settings page — confirm "Credentials
   saved.", `GET /api/v1/spotify/status` now reports
   `{"configured": true, "connected": false}`, and a "Connect Spotify"
   button now appears.
6. Confirm every other endpoint (`/health`, `/plugins`, `/todos`,
   `/weather/status`, `/news/status`, etc.) is unaffected throughout
   steps 1-5.
7. Full OAuth handshake requires a real Spotify Developer Dashboard app
   with Premium on the owning account (see "Provider decision") — not
   exercised against the live Spotify API in this session (no such app
   credentials were available); verified instead via the full
   integration-test suite's fake-provider-backed handshake
   (`test_spotify_api.py`'s `_connect()` helper exercises the exact same
   authorize → callback → status-becomes-connected → playback →
   play/pause/next/previous code path end-to-end against a fake
   provider) and via direct inspection of the constructed
   `authorize_url`/redirect responses against a running dev backend.
   Documented honestly as a verification gap requiring a real Spotify
   account, not silently skipped.

## Acceptance Criteria

- Works on Raspberry Pi, Linux, Windows, and Docker.
- Dark and light themes supported (Spotify widget, Settings section).
- No paid services required *from Digital Chintu* — satisfied
  unconditionally; see "Provider decision" for the honest accounting of
  Spotify's own (unrelated) Premium requirement.
- Feature is independently testable, with the core app fully functional
  when this feature is unconfigured.

## Definition of Done

- `backend/app/domain/spotify.py`, `app/core/spotify/spotify_provider.py`,
  `app/services/spotify_service.py`,
  `app/api/v1/endpoints/spotify.py` (registered in `router.py`),
  `app/main.py` (constructs `app.state.spotify_service` and
  `app.state.spotify_frontend_redirect_url`), `app/core/config.py`
  (three new settings). No changes needed to `app/domain/settings.py`/
  `app/services/settings_service.py`/`app/api/v1/endpoints/settings.py`
  or `app/api/v1/deps.py` — this feature introduced no new Setting and
  reused the existing `get_secrets_service` dependency as-is.
- Frontend: `frontend-dashboard/src/api/spotify.ts`/`useSpotify.ts`
  (plus a new `apiPostNoContent` helper in `api/client.ts`),
  `components/dashboard/SpotifyWidget.tsx`, wired into `DashboardPage.tsx`
  as a new tile (distinct from `NowPlayingTile`); `SettingsPage.tsx`
  extended with a Spotify section (`SpotifySettingsSection`,
  `useSpotifyCallbackFlag`); i18n keys added (English + Spanish).
- Backend tests: `test_spotify_provider.py`, `test_spotify_service.py`
  (unit — 100% coverage on every new module), `test_spotify_api.py`
  (integration) — 63 new tests; full suite at 956 passed (9 pre-existing
  environment-dependent voice-extras failures, the same ones documented
  since `015`/`016`/.../`024` — not a regression introduced here).
  Frontend:
  `SpotifyWidget.test.tsx`, extended `DashboardPage.test.tsx`/
  `App.test.tsx`/`SettingsPage.test.tsx` (the latter's fetch mocking
  converted to URL-aware dispatch — see "Testing") — full suite at 249
  passed across 42 files.
- `make lint && make test` green (backend `ruff`/`mypy`/`import-linter`;
  frontend `eslint`/`tsc`; both test suites).
- Manual QA performed against a running dev backend — see Manual QA
  above for the honest accounting of what could and couldn't be
  exercised against the live Spotify API in this environment.
- `docs/SDS/05_Media/050_Spotify.md` fleshed out. `ROADMAP.md`'s Phase 5
  entry updated. `CHANGELOG.md` updated. `backend/.env.example` updated
  with the Spotify Premium/Development Mode caveat.
- `docs/architecture/06_SECURITY.md` unchanged in substance — this
  feature is the first to actually *exercise* the OAuth-token-storage use
  case the "Secrets management" section already anticipated by name
  (`025_Spotify` is listed there as a consumer), so no new design
  decision was needed there, only reuse of the existing one.

## Sources

- `023_Weather`'s `WeatherUnavailable`/`WeatherProvider`/
  `OpenWeatherMapProvider` split, and `docs/architecture/06_SECURITY.md`'s
  "Secrets management" section — the direct template for
  `SpotifyUnavailable`/`SpotifyProvider`/`SpotifyApiProvider` and for how
  the three Spotify credentials are stored.
- `024_News`'s own "Provider decision" structure and its
  "verify current terms before committing" discipline — the direct
  template for this feature's own verified-platform-constraint writeup.
- Spotify's own developer documentation (`developer.spotify.com`) for the
  Authorization Code flow's token exchange/refresh request format and
  the current-playback response shape, fetched and verified directly
  rather than assumed from prior knowledge.
- A February 2026 report (TechCrunch) on Spotify's Developer Mode policy
  change, cross-checked against Spotify's own "Quota modes" developer
  documentation page — both independently confirm the Premium-for-
  app-owner and 5-user Development Mode cap described in "Provider
  decision" above.

## Git

Branch `feature/025-spotify` (on top of `feature/024-news`).
Conventional commits. `CHANGELOG.md` updated.
