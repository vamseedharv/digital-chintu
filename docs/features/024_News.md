# 024 News

## Status: Done

A headline feed on the Dashboard from a user-supplied RSS/Atom feed URL.
Second Phase 5 (Media & Info) feature, after `023_Weather` (which
resolved the phase's shared secrets-management precondition).

## Precondition check (secrets reuse)

The brief's precondition: reuse `023_Weather`'s secrets storage if this
feature needs an API key. **It doesn't.** RSS/Atom is a public,
standard syndication format — any feed URL is a plain, fetchable HTTP(S)
resource with no authentication of any kind. There is no API key, no
account, no OAuth client, and therefore nothing for `SecretsService`
(`backend/app/services/secrets_service.py`) to store here. This is
stated explicitly, not just assumed: a paid/keyed news API (NewsAPI.org
and similar) was considered and rejected in favor of RSS specifically
*because* the brief's own scope preference ("RSS is a safe default that
needs no API key at all — prefer it unless a specific richer source is
required") was satisfied without needing one — see "Provider decision"
below. `news_feed_url` is therefore a plain, DB-overridable Setting
(reusing `022_Google_Calendar`'s/`023_Weather`'s exact clearable-Setting
pattern), not a Secret — the entire configuration surface for this
feature is one non-sensitive URL.

## Provider decision

**RSS/Atom, bring-your-own-feed** — the same pattern
`022_Google_Calendar` already established for a calendar URL, applied to
news:

- **No API key, no account, no paid tier, no rate limit imposed by this
  app** — an operator points this at any feed they already trust (a
  newspaper's own RSS feed, a blog, an aggregator's public feed). This
  satisfies "no paid subscriptions required for core functionality"
  unconditionally, not just "there's a free tier" (unlike `023_Weather`,
  which still depends on a specific third party's continued free-tier
  terms).
- **No editorial choice baked into the app.** Digital Chintu doesn't
  hardcode or default to any specific news outlet — the same reasoning
  that kept `022`'s calendar integration content-neutral applies here:
  which news source a household trusts is exactly the kind of decision
  this self-hosted app shouldn't make on a user's behalf.
- **A specific paid/keyed news API (NewsAPI.org and similar) was
  considered and rejected**: it would have reintroduced exactly the
  "needs an API key" precondition `023_Weather` was asked to resolve
  once, for no real functional benefit over RSS for a "headline feed"
  (the brief's own scope) — RSS feeds already carry title, link,
  published date, and summary, everything a headline tile needs.
  Richer/keyed sources remain a legitimate future option (see
  "Non-goals") if a later brief explicitly asks for something RSS can't
  provide (e.g. full-article text, image thumbnails, topic
  categorization).
- **`feedparser` (BSD-2-Clause, kurtmckee/feedparser)** was chosen to
  parse the fetched feed body — actively maintained, the de facto
  standard for RSS/Atom parsing in Python, and far more robust against
  the many real-world malformed-feed quirks than hand-rolling an XML
  parser would be (the same "use a well-vetted library" reasoning
  `022_Google_Calendar` applied to `icalendar`). Verified BSD-2-Clause
  licensed and actively maintained (v6.0.12, ~15M downloads/month)
  before committing, per this repo's established dependency-licensing
  discipline.

## Objective

Give the assistant a working headline feed for one configured RSS/Atom
source, visible on the Dashboard, with zero new secrets-management
surface — proving that not every Phase 5 integration needs one.

## Scope

- Fetch a configured RSS/Atom feed URL and extract headline entries
  (title, link, published date, source, summary).
- A REST API (`GET /api/v1/news/status`, `GET /api/v1/news/headlines`)
  and a real Dashboard `NewsWidget` (headline list, each linking out to
  the source article in a new tab).
- A Settings-page field for the feed URL, genuinely clearable back to
  "not configured" (reusing the `X_provided`/`model_fields_set`
  clearable-Setting pattern).
- Read-only only — no article full-text extraction, no write path of
  any kind (see "Non-goals").

## User Stories

- As a user, I paste an RSS/Atom feed URL into Settings and see its
  latest headlines on the Dashboard.
- As a user, I click a headline and it opens the full article at the
  source, in a new tab, without leaving the Dashboard's tab behind.
- As a user who hasn't configured a feed, the Dashboard tile shows a
  friendly hint instead of an error, and everything else in the app
  works exactly as if this feature didn't exist.
- As a developer, every test in this feature runs against a fixture
  feed body or a fake provider — never a live RSS fetch.

## Functional Requirements

1. `app/domain/news.py` — `NewsHeadline` (title, link, published_at,
   source, summary), `NewsProviderError`, `NewsProvider` (Protocol) —
   framework-independent, mirroring `app/domain/calendar.py`'s shape.
2. `app/core/news/rss_provider.py` — `RssNewsProvider`: fetches the feed
   over HTTP (`httpx`, injectable `transport` for tests,
   `follow_redirects=True`) and parses the response body with
   `feedparser`. Entries missing a link are skipped (not actionable on a
   headline tile); entries missing a title fall back to "Untitled" (the
   same fallback discipline `022`'s ICS provider uses for events missing
   a `SUMMARY`). A completely unparseable body (feedparser's `bozo` flag
   set, zero entries recovered) raises `NewsProviderError`; a feed that
   parses but genuinely has zero entries is a valid empty result, not an
   error.
3. `app/services/news_service.py` — `NewsService`: validates the
   configured feed URL, delegates to the provider, raises a single
   `NewsUnavailable` for every failure mode (no URL configured, a blank
   URL, or the provider itself failing) — mirrors `WeatherUnavailable`'s/
   `CalendarUnavailable`'s "always fails soft, one exception type"
   shape.
4. `news_feed_url` — a new DB-overridable Setting
   (`app/domain/settings.py`'s `SettingKey`/`EffectiveSettings`,
   `app/services/settings_service.py`'s `update_news_feed_url`,
   `app/api/v1/endpoints/settings.py`'s `_news_feed_url_from_body`) —
   reuses the clearable-Setting pattern `022`/`023` established, with no
   paired Secret.
5. `GET /api/v1/news/status`, `GET /api/v1/news/headlines` — see APIs.
6. `frontend-dashboard/src/components/dashboard/NewsWidget.tsx` — a real
   Dashboard widget: headline list (each a link to the source, opening
   in a new tab with `rel="noopener noreferrer"`), an unconfigured/
   failed hint, and an empty state.
7. Settings page: a new "News feed URL" field (`ChipTextInput`, the same
   shape as the Calendar/Weather-location fields).

## Non-goals

- **No API key, no paid/keyed provider** — the entire point of choosing
  RSS; see "Precondition check"/"Provider decision" above. A future
  feature that genuinely needs a richer source (full-text, images,
  topic filtering) would need to revisit this and could reuse
  `SecretsService` if that source needs a credential — that's an
  explicit non-goal here, not an oversight.
- **No multi-feed aggregation** — one feed URL, one Setting, the same
  household-wide, no-per-user-scoping limitation every prior Phase 4/5
  Setting in this app already accepts.
- **No news-based voice intents** ("what's in the news") — the brief
  didn't ask for voice wiring this time, same non-goal `022`'s own
  Calendar feature declared for itself.
- **No caching/background refresh/read-tracking** — every
  `GET /api/v1/news/headlines` call fetches the feed fresh, and nothing
  persists which headlines a user has already seen. Acceptable at this
  scale; revisit only if that stops being true.
- **No summary/full-article rendering in the widget** — `NewsHeadline.summary`
  is captured in the domain model and API response (useful for a future
  feature), but deliberately not rendered by `NewsWidget` itself: this is
  a headline feed, not an article reader, and RSS summary fields can
  carry raw/escaped HTML depending on the source feed's own conventions
  that this widget has no need to sanitize or render.

## Non-functional Requirements

- Cross platform: `feedparser` is pure Python, no native dependency;
  `httpx` already proven cross-platform via `034_Search`/
  `022_Google_Calendar`/`023_Weather`. Works on Raspberry Pi, Linux,
  Windows, and Docker unmodified.
- No paid subscriptions: satisfied unconditionally — RSS/Atom feeds
  require no API key, no account, and no billing relationship with any
  third party, for any feed an operator chooses to point this at.
- Offline-first where practical: not applicable to the live fetch itself
  (inherently needs network to the configured feed host), but its
  absence degrades gracefully — see "Fails soft" below.
- Fails soft: no configured URL, a blank/whitespace-only URL, an HTTP
  error, or a completely malformed feed body all resolve to a friendly
  outcome (a 503 with a clear message) — never an unhandled exception.
  A feed with zero entries is a valid, non-error empty result.
- Core functionality unaffected when disabled: verified against a real
  running backend that every other feature (Todo, Shopping List, Notes,
  Reminders, Alarms, Calendar, Weather, Settings, health) works
  identically whether `news_feed_url` is set or not.

## UI

- Dark mode / light mode: yes, same Tailwind `dark:` conventions as
  every other widget.
- Glassmorphism: yes, via the shared `WidgetCard`/`Card` shell.
- Responsive: yes, same dashboard grid as every other widget.
- Accessibility: each headline is a real `<a>` element (not a styled
  `<div>`), so it's reachable and announced as a link by assistive
  tech; `target="_blank"` is always paired with
  `rel="noopener noreferrer"` (no `window.opener` handle leaked to the
  destination site, no referrer sent to arbitrary third-party feed
  sources).

## Backend Design

- `app/domain/news.py`: pure contract, no dependency on the rest of the
  app.
- `app/core/news/rss_provider.py`: the concrete adapter — the only
  module that imports `feedparser` directly (`httpx` is already used
  elsewhere).
- `app/services/news_service.py`: validates the URL, delegates, and
  converts every failure mode to `NewsUnavailable`.
- `app/api/v1/endpoints/news.py`: `GET /news/status` (whether a feed URL
  is *configured* — not a live fetch, mirrors `calendar.py`'s/
  `weather.py`'s own status endpoints) and `GET /news/headlines` (the
  real fetch, `503` via `NewsUnavailable`).
- `app/main.py`: constructs one `NewsService` (wrapping one
  `RssNewsProvider`) once at startup, stored on `app.state` — same
  "resolve the DB-overridable Setting fresh per request, construct the
  stateless service once" split `023_Weather`'s `WeatherService`/
  `022`'s `CalendarService` already established: the feed URL itself is
  read fresh from `SettingsService.get_effective_settings()` on every
  `GET /news/headlines` call, while the service/provider pairing
  (carrying no per-request state) is constructed once.

## Dependency decision

One new backend dependency, chosen after a licensing check (this repo's
established discipline — see `013_Text_To_Speech`'s Piper GPL-3.0 flag,
`022_Google_Calendar`'s `icalendar`/`python-dateutil` analysis,
`023_Weather`'s `cryptography` check):

- **`feedparser` (BSD-2-Clause)** — parses a fetched RSS/Atom feed body
  into headline entries. Pure Python, no native dependency, actively
  maintained (kurtmckee/feedparser, v6.0.12 at time of writing,
  ~15M downloads/month) — same "always a base dependency" tier as
  `httpx`/`icalendar`.

## Database

None — `news_feed_url` is a Setting (the existing `settings` table
already has room for arbitrary string-keyed overrides), not a new
table. No Alembic migration needed, the same "no new persistence" shape
`034_Search`/`022_Google_Calendar`'s own read-only integrations already
established.

## APIs

| Method | Path | Body | Response | Notes |
|---|---|---|---|---|
| `GET` | `/api/v1/news/status` | — | `{"available": bool}` | Whether a feed URL is *configured* — not a live fetch. |
| `GET` | `/api/v1/news/headlines` | — | `{"headlines": [{"title", "link", "published_at", "source", "summary"}, ...]}` | `503` if no feed is configured or the feed fetch/parse fails. Headlines in feed order, truncated to `NEWS_MAX_HEADLINES`. |

## WebSocket Events

None — request/response only, same as `034_Search`/`022_Google_Calendar`/
`023_Weather`.

## Configuration

- `news_feed_url` (Setting, DB-overridable via
  `GET`/`PATCH /api/v1/settings`; env default unset/`None`) — the feed
  URL itself. No paired Secret — see "Precondition check."
- `NEWS_MAX_HEADLINES` (env-only, default 10, 1-50) — result cap.
- `NEWS_TIMEOUT_SECONDS` (env-only, default 10.0, 1.0-30.0) — HTTP fetch
  timeout.

The result-cap/timeout knobs are deployment-wide tuning parameters (like
`023`'s `weather_forecast_periods`/`weather_timeout_seconds`), not
per-household preferences — only the feed URL itself needed to be
DB-overridable.

## Testing

- **Unit**: `test_rss_provider.py` (9 tests — RSS 2.0 parsing, Atom
  parsing, skips entries with no link, falls back to "Untitled" for a
  missing title, truncates to `max_results`, malformed-content raises
  `NewsProviderError`, HTTP 404/network failure both raise
  `NewsProviderError`, redirect following), `test_news_service.py` (6
  tests — a `_FakeProvider`, returns the provider's headlines,
  max-headlines forwarding, unconfigured/blank-URL/provider-failure
  raising `NewsUnavailable`, URL trimming), 5 new tests in
  `test_settings_service.py` for `news_feed_url` (default, update,
  clear, blank rejection, overlength rejection). Frontend:
  `NewsWidget.test.tsx` (7 tests — title, unconfigured hint, empty
  state, headlines rendered as real links, links open safely in a new
  tab, source shown alongside the headline, generic load error).
- **Integration**: `test_news_api.py` (7 tests — status
  unconfigured/configured, headlines `503`-when-unconfigured, headlines
  from a fake-provider-backed `NewsService` swapped onto `app.state`
  mirroring `test_calendar_api.py`'s/`test_weather_api.py`'s exact
  pattern, empty list, provider failure `503`, OpenAPI schema coverage),
  6 new tests + 6 modified full-shape assertions in
  `test_settings_api.py` for `news_feed_url` (default, set, persistence,
  clear-via-null, omit-leaves-unchanged, blank rejection). Frontend:
  `DashboardPage.test.tsx`/`App.test.tsx` (extended with a URL-aware
  `/news/headlines` stub and a News-widget-renders assertion — also
  fixed an existing Weather-widget assertion in `App.test.tsx` that
  would otherwise have become ambiguous, since "Weather isn't connected
  yet" and "News isn't connected yet" now share the substring "isn't
  connected yet"), `SettingsPage.test.tsx` (extended — populate, set,
  clear-via-blank-field).
- **E2E**: not added — no live RSS fetch in any automated test,
  consistent with `034_Search`/`022_Google_Calendar`/`023_Weather`'s own
  choice not to add E2E coverage for an external-source integration.

## Manual QA

1. With no feed configured, load the Dashboard — confirm the News tile
   shows the "isn't connected yet" hint, and every other widget
   (Reminders, Alarms, To-do, Shopping list, Notes, Calendar, Weather)
   works normally.
2. Check `GET /api/v1/news/status` directly — confirm
   `{"available": false}`.
3. Check `GET /api/v1/news/headlines` directly — confirm a `503` with a
   friendly `detail` message, not a stack trace.
4. Set a real, public RSS/Atom feed URL via the Settings page — confirm
   "Saved." and that the value persists across a reload.
5. Reload the Dashboard — confirm the News tile shows real headlines
   from the configured feed, each linking out to its source article in
   a new tab.
6. Set the URL to an unreachable/non-existent address — confirm
   `/news/status` flips to `{"available": true}` (configured) while
   `/news/headlines` still fails soft with a `503` — the Dashboard tile
   shows the same friendly hint either way, never a raw error.
7. Clear the field back to blank and save — confirm it round-trips back
   to `null` via `GET /api/v1/settings`, and the Dashboard tile returns
   to the unconfigured hint.
8. Confirm every other endpoint (`/health`, `/plugins`, `/todos`,
   `/weather/status`, etc.) is unaffected throughout steps 1-7.

Performed against a scratch-port `uvicorn` instance and a real browser
session against the Vite dev server — no database migration involved,
since this feature added no table.

## Acceptance Criteria

- Works on Raspberry Pi, Linux, Windows, and Docker.
- Dark and light themes supported (News widget, Settings field).
- No paid services required — satisfied unconditionally (no free-tier
  dependency at all, unlike `023_Weather`'s OpenWeatherMap reliance).
- Feature is independently testable, with the core app fully functional
  when this feature is unconfigured.

## Definition of Done

- `backend/app/domain/news.py`, `app/core/news/rss_provider.py`,
  `app/services/news_service.py`,
  `app/api/v1/endpoints/news.py` (registered in `router.py`),
  `app/main.py` (constructs `app.state.news_service`),
  `app/core/config.py` (three new settings), `app/domain/settings.py`/
  `app/services/settings_service.py`/
  `app/api/v1/endpoints/settings.py` (all extended for
  `news_feed_url`). `pyproject.toml` gained `feedparser`.
- Frontend: `frontend-dashboard/src/api/news.ts`/`useNews.ts`,
  `components/dashboard/NewsWidget.tsx`, wired into `DashboardPage.tsx`
  as a new tile; `SettingsPage.tsx` extended with a News feed URL field;
  i18n keys added (English + Spanish).
- Backend tests: `test_rss_provider.py`, `test_news_service.py` (unit —
  100% coverage on every new module), extended
  `test_settings_service.py`, `test_news_api.py` (integration),
  extended `test_settings_api.py` — full suite green (the same 9
  pre-existing environment-dependent voice-extras failures already
  documented since `015`/`016`/.../`023` — not a regression introduced
  here). Frontend: `NewsWidget.test.tsx`, extended
  `DashboardPage.test.tsx`/`App.test.tsx`/`SettingsPage.test.tsx` — full
  suite at 237 passed.
- `make lint && make test` green (backend `ruff`/`mypy`/`import-linter`;
  frontend `eslint`/`tsc`; both test suites).
- Manual QA performed against a running dev backend and a real browser
  session — see Manual QA above.
- `docs/SDS/05_Media/054_News.md` fleshed out. `ROADMAP.md`'s Phase 5
  entry updated. `CHANGELOG.md` updated.
- `docs/architecture/06_SECURITY.md` unchanged in substance — this
  feature adds no new secret and needed no new decision there; the
  "Precondition check" above documents the explicit reasoning for why.

## Sources

- `022_Google_Calendar`'s own `CalendarUnavailable`/`CalendarProvider`/
  `IcsCalendarProvider` shape and its bring-your-own-URL,
  content-neutral design — the direct template for
  `NewsUnavailable`/`NewsProvider`/`RssNewsProvider`.
- `023_Weather`'s `WeatherService`/`OpenWeatherMapProvider` split and its
  own "Provider decision" structure — the direct template for this
  feature's own provider-choice writeup.
- `022_Google_Calendar`'s `X_provided`/`model_fields_set`
  clearable-optional-field pattern — reused directly for
  `news_feed_url`.
- `docs/architecture/06_SECURITY.md`'s "Secrets management" section
  (resolved by `023_Weather`) — the reference this feature's own
  "Precondition check" measures itself against to confirm no reuse was
  actually needed.

## Git

Branch `feature/024-news` (on top of `feature/023-weather`).
Conventional commits. `CHANGELOG.md` updated.
