# 023 Weather

## Status: Done

Current conditions plus a short forecast for a configured location,
surfaced on the Dashboard. Opens Phase 5 (Media & Info), after Phase 4
closed with `022_Google_Calendar`.

## Precondition check (stated explicitly, per the brief's own precondition)

The brief flagged, up front, that `BACKLOG.md`'s "Security" section
tracks *"Decide a secrets-management story before Phase 5 (Media & Info)
integrations need API keys/OAuth tokens — plain `.env` won't be
appropriate for multi-user or shared deployments,"* and that this is the
first Phase 5 feature to actually need one solved: `022_Google_Calendar`
(the prior feature) deliberately avoided the question by scoping itself
to a credential shape that didn't need it (a read-only ICS feed URL, not
a real API key). Weather genuinely needs a third-party API key, so this
item had to be resolved here, first, as shared groundwork — not solved
ad hoc for Weather alone.

**Path taken: an encrypted `secrets` table + a single env-only master
key (Fernet symmetric encryption), designed as a generic mechanism every
later Phase 5 integration (`024_News`, `025_Spotify`, `026_YouTube`,
`027_Photo_Frame`, `028_Media_Controller`) consumes rather than
re-solving.** Full design rationale — including why an OS keyring and a
full external vault (HashiCorp Vault, etc.) were both considered and
rejected — lives in
[docs/architecture/06_SECURITY.md](../architecture/06_SECURITY.md)'s
"Secrets management" section, not duplicated here. In short:

- `backend/app/services/secrets_service.py`'s `SecretsService` —
  `set_secret(name, value)` / `get_secret(name)` / `delete_secret(name)`
  / `list_secret_names()` — the shared contract every future feature
  calls in-process.
- `backend/app/core/secrets/fernet_encryptor.py`'s `FernetEncryptor` —
  the only module importing `cryptography`.
- `secrets` table (`backend/app/db/models.py`'s `SecretModel`, migration
  `0008_create_secrets_table.py`) — the eighth real table, holding
  ciphertext only, never plaintext.
- `SECRET_ENCRYPTION_KEY` (env-only, never DB-overridable) — unset means
  secret storage is unavailable, the same fail-soft posture every other
  optional integration in this app already has.
- **No REST endpoint ever returns a decrypted value.** A generic
  introspection router (`GET /api/v1/secrets`, `DELETE /api/v1/secrets/{name}`)
  covers names-and-revocation only; Weather's own
  `PUT`/`DELETE /api/v1/weather/api-key` is the write path, returning
  only `{"configured": bool}`.

This is a real, general secrets store — unlike `022`'s narrower
"this specific credential shape doesn't need one" argument, this
resolves `BACKLOG.md`'s item outright.

## Provider decision

**OpenWeatherMap**, chosen over two alternatives after checking current
terms (free tiers change — this was verified against OpenWeatherMap's
and WeatherAPI.com's own pricing pages, not assumed from memory):

- **OpenWeatherMap** (chosen): free tier covers Current Weather Data and
  the 5-day/3-hour-step Forecast — the exact "current conditions + short
  forecast" shape this feature needed — at 60 calls/minute and
  1,000,000 calls/month, requiring only an email signup (no credit
  card). Extremely well-established (in production since ~2012), so the
  free tier is unlikely to disappear without notice the way a newer
  provider's might.
- **WeatherAPI.com** (considered, not chosen): also free-tier-with-API-key,
  but its free plan (100K calls/month per its own pricing page — some
  third-party sources cite figures as high as 1M, an inconsistency
  itself worth treating with caution) is more limited and less
  battle-tested than OpenWeatherMap's, and had at least one report of a
  prior free-plan disruption. Not chosen given the direct alternative
  with equal functionality and a longer track record.
- **Open-Meteo** (considered, not chosen — the interesting rejection):
  genuinely free, no API key at all, no signup, 10,000 calls/day for
  non-commercial use. Rejected specifically *because* it needs no key —
  this feature's brief explicitly wanted a provider needing a real
  credential, to prove out the secrets-management mechanism above
  against a genuine secret rather than leaving it unexercised by the
  very feature that resolved the precondition. Worth reconsidering as a
  keyless fallback/alternative in a future revision if OpenWeatherMap's
  terms change.

## Objective

Give the assistant a working view of current weather conditions and a
short forecast for one configured location — visible on the Dashboard —
while resolving the secrets-management precondition every other Phase 5
feature also needs.

## Scope

- Fetch current conditions (temperature, feels-like, condition,
  humidity, wind) and a short forecast (up to the next 24h, in 3-hour
  steps) for a configured location.
- A REST API (`GET /api/v1/weather/status`, `GET /api/v1/weather/current`)
  and a real Dashboard `WeatherWidget` (current temperature/condition,
  feels-like/humidity/wind detail line, a short forecast strip).
- A Settings-page field for the location (a plain, clearable Setting —
  not a secret, see "Settings vs. Secrets" below) and a separate,
  write-only field for the OpenWeatherMap API key (a Secret, never
  echoed back).
- The generic secrets-management mechanism itself (see "Precondition
  check" above) — the actual bulk of this feature's engineering effort,
  even though `024`-`028` will be where it's reused.

## Settings vs. Secrets

Two independent configuration pieces, deliberately stored two different
ways:

- **`weather_location`** — a plain, DB-overridable Setting (extends
  `app/domain/settings.py`'s `SettingKey`/`EffectiveSettings`, reusing
  `022_Google_Calendar`'s exact clearable-to-`null` pattern via
  `SettingsRepository.delete()`/`_weather_location_from_body`'s
  `model_fields_set` check). A location string ("London,GB") is not
  sensitive — it belongs alongside `app_name`/`default_theme`, not
  behind encryption.
- **The OpenWeatherMap API key** — a Secret
  (`SecretsService.set_secret("weather_api_key", ...)`), set via
  `PUT /api/v1/weather/api-key` and cleared via
  `DELETE /api/v1/weather/api-key`, never a field on
  `SettingsResponse`/`SettingsUpdate`. `GET /api/v1/settings` never
  reflects it, by design.

A future feature pairing a non-sensitive setting with a real credential
(most of `024`-`028` will) should follow this same split, not put both
in one place for convenience.

## User Stories

- As a user, I enter my city and an OpenWeatherMap API key in Settings
  and see current conditions and a short forecast on the Dashboard.
- As a user who hasn't configured a location or API key, the Dashboard
  tile shows a friendly hint instead of an error, and everything else in
  the app works exactly as if this feature didn't exist.
- As a user, once I save my API key, it is never shown back to me again
  in any form — the Settings field is always blank, by design.
- As a developer building a future Phase 5 integration (`024`-`028`), I
  can call `SecretsService` directly for my own credential without
  inventing a new storage mechanism.
- As a developer, every test in this feature runs against a fake
  provider/encryptor — never a live OpenWeatherMap call, and never real
  Fernet in `SecretsService`'s own unit tests.

## Functional Requirements

1. `app/domain/secrets.py` — `Encryptor` (Protocol), `EncryptionError`.
   `app/core/secrets/fernet_encryptor.py` — `FernetEncryptor`, the only
   module importing `cryptography`.
2. `app/repositories/secrets_repository.py` — `SecretsRepository`: plain
   CRUD over the `secrets` table, no encryption of its own.
3. `app/services/secrets_service.py` — `SecretsService`/
   `SecretsUnavailable`: validates name/value, delegates encryption,
   converts every failure mode (no key configured, wrong key,
   corrupted ciphertext) to one exception type — mirrors
   `CalendarUnavailable`/`SearchUnavailable`'s shape.
4. `app/domain/weather.py` — `CurrentConditions`, `ForecastPeriod`,
   `WeatherSnapshot`, `WeatherProviderError`, `WeatherProvider`
   (Protocol) — framework-independent, mirroring `app/domain/calendar.py`'s
   shape.
5. `app/core/weather/openweathermap_provider.py` — `OpenWeatherMapProvider`:
   calls OpenWeatherMap's `/weather` and `/forecast` endpoints
   (`httpx`, injectable `transport` for tests), maps HTTP/parse failures
   to `WeatherProviderError`.
6. `app/services/weather_service.py` — `WeatherService`/
   `WeatherUnavailable`: validates the location, delegates to the
   provider, raises one exception for "no location", "no API key", or
   "provider failed."
7. `weather_location` — a new DB-overridable Setting (see "Settings vs.
   Secrets" above).
8. `GET /api/v1/weather/status`, `GET /api/v1/weather/current`,
   `PUT`/`DELETE /api/v1/weather/api-key` — see APIs.
9. `GET /api/v1/secrets`, `DELETE /api/v1/secrets/{name}` — the generic
   secrets introspection surface (see "Precondition check").
10. `frontend-dashboard/src/components/dashboard/WeatherWidget.tsx` — a
    real Dashboard widget, replacing the last `PlaceholderWidget` tile
    (which is now dead code and was deleted, along with its test).
11. Settings page: a new "Weather location" field (plain text, same
    `ChipTextInput` pattern as the calendar URL field) and a separate
    `WeatherApiKeyField` sub-component with its own Save/Clear buttons
    and its own success/error messaging — not part of the main form's
    `handleSubmit`, since it hits a different endpoint entirely.

## Non-goals

- **No hourly/daily-aggregate forecast beyond OpenWeatherMap's native
  3-hour steps** — the free tier's own granularity is used as-is, no
  client- or server-side re-aggregation.
- **No multi-location support** — one location, one Setting, the same
  household-wide, no-per-user-scoping limitation every prior Setting in
  this app already accepts.
- **No weather-based voice intents** ("what's the weather today") — not
  asked for in this brief; a natural follow-up once `015_Intent_Router`
  needs another built-in.
- **No caching/background refresh** — every `GET /api/v1/weather/current`
  fetches fresh (two calls: current + forecast). Acceptable at this
  scale; revisit only if that stops being true.
- **No secret rotation/versioning UI** — `SecretsService` overwrites a
  named secret in place; there is no history of prior values, no
  scheduled rotation. Matches this app's existing "no vault-grade
  guarantees" scope decision (see 06_SECURITY.md).
- **No OS-keyring integration** — considered and rejected for secret
  storage generally (see 06_SECURITY.md), not just for Weather.

## Non-functional Requirements

- Cross platform: `cryptography` ships prebuilt wheels including ARM
  (Raspberry Pi); `httpx` already proven cross-platform via
  `034_Search`/`022_Google_Calendar`. Works on Raspberry Pi, Linux,
  Windows, and Docker unmodified.
- No paid subscriptions: OpenWeatherMap's free tier requires only an
  email signup, no credit card, no billing account — verified against
  its current pricing page before committing (see "Provider decision").
- Fails soft: no configured location, no configured API key, an HTTP
  error, a malformed response, or no encryption key configured all
  resolve to a friendly outcome (a 503 with a clear message) — never an
  unhandled exception. Verified specifically: `SecretsService.get_secret()`
  raises the same `SecretsUnavailable` whether the key was never
  configured or configuration was later removed with existing secrets
  still in the table.
- Core functionality unaffected when disabled: every other feature
  (Todo, Shopping List, Notes, Reminders, Alarms, Calendar, Settings,
  health) works identically whether Weather/secrets are configured or
  not.
- Data minimization / least exposure: the API key is never returned by
  any endpoint once saved, never logged, and stored only as ciphertext
  — see 06_SECURITY.md for the full design.

## UI

- Dark mode / light mode: yes, same Tailwind `dark:` conventions and
  `WidgetCard` shell as every other widget.
- Glassmorphism: yes, via `WidgetCard`/`Card`.
- Responsive: yes, same dashboard grid as every other widget.
- Accessibility: current-conditions icon is `aria-hidden`, forecast
  strip items are plain list items with visible text (time + icon +
  temperature), the API key field's Save/Clear buttons are labeled
  distinctly ("Save key"/"Clear key", not a bare "Save"/"Clear") so
  screen-reader users and `getByRole` queries alike can distinguish them
  from the main form's own Save button.

## Backend Design

- `app/domain/secrets.py`/`app/domain/weather.py`: pure contracts, no
  dependency on the rest of the app.
- `app/core/secrets/fernet_encryptor.py`: the only module importing
  `cryptography`. `app/core/weather/openweathermap_provider.py`: the
  only module importing `httpx` for weather specifically (already a
  base dependency via `034_Search`/`022_Google_Calendar`).
- `app/repositories/secrets_repository.py`: plain CRUD, no encryption.
- `app/services/secrets_service.py`/`app/services/weather_service.py`:
  validate, delegate, convert every failure mode to one exception type
  each.
- `app/api/v1/endpoints/secrets.py`/`weather.py`: status+action split,
  `SecretsUnavailable`/`WeatherUnavailable` → `503`.
- `app/api/v1/deps.py`'s `get_secrets_service`: the first dependency
  provider combining a per-request DB session (like every other
  `get_*_service`) with a startup-constructed singleton
  (`app.state.secret_encryptor`) — read via `request.app.state` so tests
  can swap it after `create_app()` returns, the same seam
  `app/api/v1/endpoints/calendar.py` already relies on for
  `app.state.calendar_service`.
- `app/main.py`: constructs `secret_encryptor` once (a `FernetEncryptor`
  if `SECRET_ENCRYPTION_KEY` is set and valid, else `None`, logged and
  left unavailable rather than crashing startup) and
  `app.state.weather_service` (wrapping one `OpenWeatherMapProvider`) —
  same "resolve DB-backed inputs fresh per request, construct the
  stateless adapter once" split `022_Google_Calendar` already
  established for its own `CalendarService`.

## Dependency decision

One new backend dependency, chosen after a licensing check (this repo's
established discipline — see `013_Text_To_Speech`'s Piper GPL-3.0 flag,
`022_Google_Calendar`'s `python-dateutil`-over-`recurring-ical-events`
analysis):

- **`cryptography`** (Apache-2.0/BSD-3-Clause dual-licensed) — Fernet
  symmetric encryption for the secrets store. Actively maintained,
  prebuilt wheels including ARM, no GPL/CC-NC concern. No new dependency
  was needed for weather itself — `httpx` is already a base dependency.

## Database

`secrets` — a new table (migration `0008_create_secrets_table.py`), see
[docs/architecture/03_DATABASE_DESIGN.md](../architecture/03_DATABASE_DESIGN.md)'s
own `secrets` schema entry for the full column-level design.
`weather_location` is a Setting (the existing `settings` table), not a
new column of its own — no migration needed for it.

## APIs

| Method | Path | Body | Response | Notes |
|---|---|---|---|---|
| `GET` | `/api/v1/weather/status` | — | `{"available": bool}` | Whether a location *and* an API key are both configured — not a live fetch. |
| `GET` | `/api/v1/weather/current` | — | `{"location", "current": {...}, "forecast": [...]}` | `503` if not configured or the provider fails. |
| `PUT` | `/api/v1/weather/api-key` | `{"api_key": str}` | `{"configured": true}` | `503` if no `SECRET_ENCRYPTION_KEY` is configured. Never returns the key. |
| `DELETE` | `/api/v1/weather/api-key` | — | `{"configured": false}` | Idempotent — clearing an already-unset key is not an error. |
| `GET` | `/api/v1/secrets` | — | `{"names": [str, ...]}` | Names only, never values. Generic, covers every stored secret. |
| `DELETE` | `/api/v1/secrets/{name}` | — | `204 No Content` | Idempotent, same reasoning as the weather-specific delete. |

`weather_location` itself is read/written via the existing
`GET`/`PATCH /api/v1/settings` (see `022_Google_Calendar`'s own table for
that endpoint's shape — unchanged here beyond the new field).

## WebSocket Events

None — request/response only, same as `034_Search`/`022_Google_Calendar`.

## Configuration

- `weather_location` (Setting, DB-overridable via
  `GET`/`PATCH /api/v1/settings`; env default unset/`None`) — the
  location itself.
- `SECRET_ENCRYPTION_KEY` (env-only, never DB-overridable; unset means
  all secret storage is unavailable) — see 06_SECURITY.md.
- `WEATHER_FORECAST_PERIODS` (env-only, default 8, 1-40) — how many
  3-hour forecast steps to return (8 ≈ next 24h; OpenWeatherMap's free
  tier caps at 40 ≈ 5 days).
- `WEATHER_TIMEOUT_SECONDS` (env-only, default 10.0, 1.0-30.0) — HTTP
  fetch timeout.

The forecast-periods/timeout knobs are deployment-wide tuning
parameters (like `022`'s `calendar_lookahead_days`/
`calendar_timeout_seconds`), not per-household preferences.

## Testing

- **Unit**: `test_fernet_encryptor.py` (5 tests — roundtrip,
  non-plaintext ciphertext, malformed-key/wrong-key/garbage-ciphertext
  all raising `EncryptionError`), `test_secrets_service.py` (15 tests —
  a fake `Encryptor`, available/unavailable, set/get/delete/list,
  unavailable-on-write, unavailable-on-read-with-existing-value,
  decrypt-failure, delete/list working without an encryptor configured,
  blank name/value rejection), `test_openweathermap_provider.py` (10
  tests — current conditions parsing, location resolution from
  name+country, forecast ordering/truncation, query params sent, 401/404/
  network/malformed-JSON/malformed-payload all raising
  `WeatherProviderError`), `test_weather_service.py` (8 tests — a fake
  provider, forecast-periods forwarding, no-location/no-api-key/
  provider-failure raising `WeatherUnavailable`, location trimming), 5
  new tests in `test_settings_service.py` for `weather_location`
  (default, update, clear, blank/overlength rejection). Frontend:
  `WeatherWidget.test.tsx` (6 tests — title, unconfigured hint, current
  temperature/description, feels-like/humidity/wind detail line,
  forecast periods, generic load error).
- **Integration**: `test_secrets_api.py` (7 tests — list empty/populated,
  never-includes-plaintext, delete removes/is-idempotent-on-unknown-name/
  works-without-an-encryptor, OpenAPI schema coverage),
  `test_weather_api.py` (15 tests — status unconfigured/partially-
  configured/fully-configured, current 503-when-unconfigured/success/
  provider-failure, API key set-503-without-encryption/set-succeeds/
  rejects-blank, delete-clears/is-idempotent, key-never-returned-by-any-
  endpoint, OpenAPI schema coverage), extended `test_migrations.py` (2
  tests — `secrets` table created/removed independently), 6 new tests +
  6 modified full-shape assertions in `test_settings_api.py` for
  `weather_location`. Frontend: `DashboardPage.test.tsx`/`App.test.tsx`
  (extended with a URL-aware `/weather/current` stub and a real-widget-
  renders assertion, replacing the old placeholder-tile assertion),
  `SettingsPage.test.tsx` (extended — populate/save/clear location, save/
  clear/error for the API key via its own endpoint, distinct from the
  main settings PATCH).
- **E2E**: not added — no live OpenWeatherMap call in any automated
  test, consistent with `034_Search`/`022_Google_Calendar`'s own choice
  not to add E2E coverage for an external-provider integration.

## Manual QA

1. With no location or API key configured, load the Dashboard — confirm
   the Weather tile shows the "isn't connected yet" hint, and every
   other widget (Reminders, Alarms, To-do, Shopping list, Notes,
   Calendar) works normally.
2. Check `GET /api/v1/weather/status` directly — confirm
   `{"available": false}`.
3. Check `GET /api/v1/weather/current` directly — confirm a `503` with
   a friendly `detail` message, not a stack trace.
4. Attempt `PUT /api/v1/weather/api-key` with no `SECRET_ENCRYPTION_KEY`
   set — confirm `503`, and that the value was not written anywhere in
   plaintext (checked directly against the SQLite file).
5. Set `SECRET_ENCRYPTION_KEY`, restart, set a location via the
   Settings page and a real OpenWeatherMap API key via its own field —
   confirm "Saved."/"API key saved." and that the Dashboard tile now
   shows real current conditions and a forecast strip.
6. Confirm `GET /api/v1/settings` never includes the API key in its
   response body.
7. Clear the API key via the Settings page's "Clear key" button —
   confirm the Dashboard tile returns to the unconfigured hint even
   though the location is still set (status requires *both*).
8. Restart the backend with a *different* `SECRET_ENCRYPTION_KEY` after
   a secret was already stored — confirm `GET /api/v1/weather/current`
   fails soft (`503`, not a crash) since the old ciphertext can no
   longer be decrypted with the new key — the documented "no recovery"
   consequence of losing/rotating the key (see 06_SECURITY.md).
9. Confirm every other endpoint (`/health`, `/plugins`, `/todos`, etc.)
   is unaffected throughout steps 1-8.

Performed against a throwaway SQLite DB (fresh `alembic upgrade head`,
now including `0008_create_secrets_table.py`), a scratch-port `uvicorn`
instance, and a real browser session against the Vite dev server.

## Acceptance Criteria

- Works on Raspberry Pi, Linux, Windows, and Docker.
- Dark and light themes supported (Weather widget, Settings fields).
- No paid services required — OpenWeatherMap's free tier needs only an
  email signup, never a credit card, and is never required for the rest
  of the app to function.
- Feature is independently testable, with the core app fully functional
  when this feature is unconfigured.

## Definition of Done

- Secrets groundwork: `backend/app/domain/secrets.py`,
  `app/core/secrets/fernet_encryptor.py`,
  `app/repositories/secrets_repository.py`,
  `app/services/secrets_service.py`,
  `app/api/v1/endpoints/secrets.py` (registered in `router.py`),
  `app/api/v1/deps.py` (`get_secrets_service`), `app/db/models.py`
  (`SecretModel`), migration `0008_create_secrets_table.py`,
  `app/core/config.py` (`secret_encryption_key`), `app/main.py`
  (constructs `app.state.secret_encryptor`). `pyproject.toml` gained
  `cryptography`.
- Weather: `app/domain/weather.py`,
  `app/core/weather/openweathermap_provider.py`,
  `app/services/weather_service.py`,
  `app/api/v1/endpoints/weather.py` (registered in `router.py`),
  `app/main.py` (constructs `app.state.weather_service`),
  `app/core/config.py` (three new settings), `app/domain/settings.py`/
  `app/services/settings_service.py`/
  `app/api/v1/endpoints/settings.py` (all extended for
  `weather_location`).
- Frontend: `frontend-dashboard/src/api/weather.ts`/`useWeather.ts`,
  `components/dashboard/WeatherWidget.tsx`, wired into
  `DashboardPage.tsx` replacing the last `PlaceholderWidget` usage
  (`PlaceholderWidget.tsx` and its test deleted as dead code);
  `SettingsPage.tsx` extended with a location field and a
  `WeatherApiKeyField` sub-component; `api/client.ts` gained `apiPut`;
  i18n keys added (English + Spanish).
- Backend tests: `test_fernet_encryptor.py`, `test_secrets_service.py`,
  `test_openweathermap_provider.py`, `test_weather_service.py` (unit —
  100% coverage on every new module), extended `test_settings_service.py`/
  `test_migrations.py`, `test_secrets_api.py`, `test_weather_api.py`
  (integration), extended `test_settings_api.py` — full suite green
  (860 passed; the same 9 pre-existing environment-dependent voice-extras
  failures already documented since `015`/`016`/`031`/`032`/`033`/`034`/
  `017`/`018`/`019`/`020`/`021`/`022` — not a regression introduced
  here). Frontend: `WeatherWidget.test.tsx`, extended
  `DashboardPage.test.tsx`/`App.test.tsx`/`SettingsPage.test.tsx` — full
  suite at 225 passed.
- `make lint && make test` green (backend `ruff`/`mypy`/`import-linter`;
  frontend `eslint`/`tsc`; both test suites).
- Manual QA performed against a running dev backend and a real browser
  session — see Manual QA above.
- `docs/SDS/05_Media/053_Weather.md` fleshed out.
- `docs/architecture/06_SECURITY.md` updated with the full secrets-
  management design (the primary documentation deliverable of this
  feature's precondition). `docs/architecture/03_DATABASE_DESIGN.md`
  updated with the `secrets` table's schema entry, resolving its own
  "No secrets/encrypted columns" tracked gap.
  `ROADMAP.md`'s Phase 5 entry updated. `CHANGELOG.md` updated.
  `BACKLOG.md`'s secrets-management item marked resolved, pointing at
  `06_SECURITY.md`.

## Sources

- `022_Google_Calendar`'s own `CalendarUnavailable`/`CalendarProvider`/
  `IcsCalendarProvider` shape — the direct template for
  `WeatherUnavailable`/`WeatherProvider`/`OpenWeatherMapProvider`, and
  for the fail-soft, single-exception-type discipline.
- `033_Context_Memory`'s generic key/value table + inspectable/
  revocable API principle — the direct template for the `secrets` table
  and its own `GET`/`DELETE` introspection endpoints (minus ever
  returning a value).
- `022_Google_Calendar`'s `X_provided`/`model_fields_set` clearable-
  optional-field pattern — reused directly for `weather_location`.
- `BACKLOG.md`'s "Decide a secrets-management story before Phase 5" item
  — the direct source of this feature's central precondition decision,
  resolved here.

## Git

Branch `feature/023-weather` (on top of the `ui/redo-1` merge into
`feature/022-google-calendar`). Conventional commits. `CHANGELOG.md`
updated.
