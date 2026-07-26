# 053 Weather

Status: **implemented** — see
[docs/features/023_Weather.md](../../features/023_Weather.md) for the
full design rationale (the secrets-management precondition decision, the
OpenWeatherMap-vs-Open-Meteo-vs-WeatherAPI.com provider analysis, and the
Settings-vs-Secrets split). This document is the domain-area reference;
the feature doc is the authoritative "why."

## Purpose

Give the assistant a working view of current weather conditions and a
short forecast for one configured location, visible on the Dashboard —
while resolving, as shared groundwork, the secrets-management story every
other Phase 5 (Media & Info) integration also needs. Opens Phase 5.

## Context

The first Phase 5 feature, and the first to genuinely need a real
third-party API key rather than a lower-sensitivity credential shape
(unlike `044_Calendar`'s deliberately-scoped-to-avoid-OAuth ICS feed URL —
see that doc's own Context). `BACKLOG.md`'s "Decide a secrets-management
story before Phase 5" item is resolved here, not deferred again — designed
once as generic infrastructure (`SecretsService`, an encrypted `secrets`
table, `SECRET_ENCRYPTION_KEY`) so `050_Spotify`, `051_YouTube`,
`052_Photo_Frame`, and `054_News` can consume it directly instead of
each re-solving credential storage. Reuses
`008_Settings`'s DB-override mechanism for the non-sensitive location
field, and `044_Calendar`'s clearable-Setting (`X_provided`/
`model_fields_set`) pattern.

## User Stories

- As a user, I enter my city and an OpenWeatherMap API key in Settings
  and see current conditions and a short forecast on the Dashboard.
- As a user who hasn't configured a location or API key, the Dashboard
  tile shows a friendly hint, and every other feature works exactly as
  before.
- As a user, my API key is never shown back to me once saved — the field
  is always blank, by design.
- As a developer building a future Phase 5 integration, I can call
  `SecretsService` directly for my own credential without inventing a new
  storage mechanism.
- As a developer, every test runs against a fake provider/encryptor —
  never a live OpenWeatherMap call, never real Fernet in `SecretsService`'s
  own unit tests.

## Functional Requirements

1. `app/domain/secrets.py`/`app/core/secrets/fernet_encryptor.py` —
   `Encryptor` (Protocol), `EncryptionError`, `FernetEncryptor` (the only
   module importing `cryptography`).
2. `app/repositories/secrets_repository.py`/`app/services/secrets_service.py`
   — `SecretsService`: `set_secret`/`get_secret`/`delete_secret`/
   `list_secret_names`, raising `SecretsUnavailable` for any failure mode
   (no key configured, wrong key, corrupted ciphertext).
3. `app/domain/weather.py` — `CurrentConditions`, `ForecastPeriod`,
   `WeatherSnapshot`, `WeatherProviderError`, `WeatherProvider` (Protocol).
4. `app/core/weather/openweathermap_provider.py` — `OpenWeatherMapProvider`:
   calls OpenWeatherMap's Current Weather Data + 5 Day/3 Hour Forecast
   endpoints (`httpx`, injectable `transport` for tests).
5. `app/services/weather_service.py` — `WeatherService`: resolves the
   location, delegates, raises `WeatherUnavailable` for any failure mode
   (no location, no API key, or the provider failed).
6. `weather_location` — a new DB-overridable Setting, clearable back to
   `null` (reusing `044_Calendar`'s exact pattern). The API key is
   deliberately **not** a Setting — it's a Secret.
7. `GET /api/v1/weather/status`, `GET /api/v1/weather/current`,
   `PUT`/`DELETE /api/v1/weather/api-key`, `GET /api/v1/secrets`,
   `DELETE /api/v1/secrets/{name}`.
8. `frontend-dashboard/src/components/dashboard/WeatherWidget.tsx` — a
   real Dashboard widget, replacing the last remaining `PlaceholderWidget`
   tile.

## Non-functional Requirements

- Cross platform — `cryptography` ships prebuilt wheels including ARM
  (Raspberry Pi); `httpx` already proven cross-platform. Works on
  Raspberry Pi, Linux, Windows, and Docker unmodified.
- No paid subscriptions — OpenWeatherMap's free tier (1,000,000 calls/
  month, 60/minute) needs only an email signup, no credit card, verified
  against its current pricing page before committing.
- Offline-first where practical: not applicable to the live fetch itself,
  but its absence degrades gracefully.
- Fails soft: no configured location/API key, an HTTP error, a malformed
  response, or no encryption key configured all resolve to a friendly
  outcome, never an unhandled exception.
- Data minimization / least exposure: the API key is encrypted at rest,
  never returned by any endpoint once saved, and never logged.

## UI

- Dark mode / light mode: yes, same Tailwind `dark:` conventions as every
  other widget.
- Glassmorphism: yes, via the shared `WidgetCard`/`Card` shell.
- Responsive: yes, same dashboard grid as every other widget.
- Accessibility: the API key field's Save/Clear buttons are labeled
  distinctly from the main Settings form's own Save button ("Save key"/
  "Clear key"), not an ambiguous bare "Save"/"Clear".

## Backend

- FastAPI: `app/api/v1/endpoints/secrets.py`, `weather.py`.
- Clean Architecture: `app/domain/{secrets,weather}.py` -> `app/services/
  {secrets_service,weather_service}.py` (-> `app/core/secrets/
  fernet_encryptor.py`/`app/core/weather/openweathermap_provider.py`, the
  concrete adapters) -> consumed by the endpoint modules above.
- Service Layer: `SecretsService`, `WeatherService`.
- Repository Layer: `SecretsRepository` (the `secrets` table). Weather
  itself has no persistence of its own — the two pieces of state
  (location, API key) live in the existing `SettingsRepository` and the
  new `SecretsRepository` respectively.

## Database

`secrets` — a new table (the eighth), holding ciphertext only, never
plaintext — see
[docs/architecture/03_DATABASE_DESIGN.md](../../architecture/03_DATABASE_DESIGN.md)'s
own schema entry. `weather_location` is a Setting, not a new column —
see the feature doc's own Database section.

## APIs

| Method | Path | Body | Response |
|---|---|---|---|
| `GET` | `/api/v1/weather/status` | — | `{"available": bool}` |
| `GET` | `/api/v1/weather/current` | — | `{"location", "current": {...}, "forecast": [...]}` (`503` if unavailable) |
| `PUT` | `/api/v1/weather/api-key` | `{"api_key": str}` | `{"configured": true}` (`503` if no encryption key configured) |
| `DELETE` | `/api/v1/weather/api-key` | — | `{"configured": false}` (idempotent) |
| `GET` | `/api/v1/secrets` | — | `{"names": [str, ...]}` — generic introspection, names only |
| `DELETE` | `/api/v1/secrets/{name}` | — | `204 No Content` (idempotent) |

`weather_location` itself is read/written via the existing
`GET`/`PATCH /api/v1/settings`.

## WebSocket Events

None — request/response only.

## Configuration

`weather_location` (Setting, DB-overridable, unset by default),
`SECRET_ENCRYPTION_KEY` (env-only, never DB-overridable — the master key
protecting every secret), `WEATHER_FORECAST_PERIODS` (default 8),
`WEATHER_TIMEOUT_SECONDS` (default 10.0) — the latter two env-only, not
DB-overridable. See the feature doc's Configuration section, and
[docs/architecture/06_SECURITY.md](../../architecture/06_SECURITY.md)'s
"Secrets management" section for the full `SECRET_ENCRYPTION_KEY` design.

## Testing

- **Unit**: `tests/unit/test_fernet_encryptor.py`,
  `test_secrets_service.py`, `test_openweathermap_provider.py`,
  `test_weather_service.py`, extended `test_settings_service.py`.
  Frontend: `WeatherWidget.test.tsx`.
- **Integration**: `tests/integration/test_secrets_api.py`,
  `test_weather_api.py`, extended `test_settings_api.py`,
  `test_migrations.py`. Frontend: `DashboardPage.test.tsx`/
  `App.test.tsx`/`SettingsPage.test.tsx` (extended).
- **E2E**: not added — see the feature doc's Testing section for why.

## Manual QA

See `docs/features/023_Weather.md`'s own Manual QA checklist — the same
steps, not duplicated here.

## Claude Code Prompt

Implement this feature end-to-end without breaking previous features.
Update tests, documentation, changelog, and provide a conventional commit
message. *(Fulfilled — see `docs/features/023_Weather.md`, Status: Done.)*

## Definition of Done

Production-ready: implemented, tested (100% coverage on every new backend
module), documented, and verified against a running dev backend and a
real browser session — see `docs/features/023_Weather.md`'s own
Definition of Done for the complete file list and verification results.
