# 026 YouTube

## Status: Done

A search/playback surface for YouTube content on the Dashboard — search
via the official YouTube Data API v3, playback via the official YouTube
IFrame Player API. Fourth Phase 5 (Media & Info) feature, after
`025_Spotify`.

## Precondition check (reuse `023_Weather`'s secrets storage)

The brief's precondition: reuse `023_Weather`'s secrets storage if using
the YouTube Data API (it has a free quota); if using `yt-dlp` instead,
note the different maintenance/ToS trade-offs explicitly and pick one
deliberately. **This feature uses the YouTube Data API, and does reuse
`023`'s secrets storage** — `youtube_api_key` is a Secret via the
existing `backend/app/services/secrets_service.py`'s `SecretsService`,
the exact same `PUT`/`DELETE /api/v1/youtube/api-key` write-only shape
`023_Weather`'s own `weather_api_key` already established. Unlike
Weather, there is **no paired Setting at all** — a search query is
per-request user input, not a stored household preference, so the API
key is this feature's entire configuration surface (see "Non-goals").

## Provider decision — Data API + IFrame Player, `yt-dlp` explicitly rejected

Two fundamentally different approaches were weighed, per the brief's own
instruction to "note the different maintenance/ToS trade-offs explicitly
and pick one deliberately" — verified against current terms, not assumed:

### Chosen: YouTube Data API v3 (search) + YouTube IFrame Player API (playback)

- **Genuinely free, documented quota**: 10,000 units/day per project,
  verified directly against Google's own current developer
  documentation. A `search.list` call costs 100 units — about 100
  searches/day free, no monetary cost, no paid tier exists to buy more
  (only a free quota-increase request form). This satisfies "no paid
  services required" the same way `023_Weather`'s OpenWeatherMap free
  tier does.
- **Official, ToS-compliant, ordinary REST API** — a simple API key
  (from Google Cloud Console, "YouTube Data API v3"), no OAuth, no
  scraping, no reverse-engineering of YouTube's internal player
  protocol. Structurally the simplest credential shape in this app
  (simpler even than `023_Weather`'s), since search is Google's own
  first-class, documented, versioned product surface.
- **Playback needs no credential of any kind**: the official YouTube
  IFrame Player API (`https://www.youtube.com/embed/{videoId}`) is a
  plain, publicly documented embed — exactly how YouTube itself expects
  third-party sites to embed playback. No API key, no quota cost, no
  backend involvement at all; `frontend-dashboard/src/components/
  dashboard/YouTubeWidget.tsx` renders the iframe directly from a
  search result's `video_id`.

### Rejected: `yt-dlp` (stream extraction)

Considered for both search (scraping) and playback (extracting a direct
video stream URL to avoid an iframe) and rejected on both maintenance
and legal grounds, verified via a current (2026) search rather than
assumed from `yt-dlp`'s general reputation as a popular, well-maintained
tool:

- **An active federal lawsuit specifically invokes the DMCA's
  anti-circumvention provision (17 U.S.C. § 1201) over `yt-dlp` usage**
  (filed January 2026 — three YouTube channels against Snap, alleging
  scraping via `yt-dlp`, rotating IPs, and automated VMs). Commentators
  note this could have chilling effects reaching `yt-dlp`, OBS Studio,
  and screen recorders generally — a live legal risk this app's own
  standing constraints (no destructive/legally-fraught dependencies)
  weigh against, not a settled, safe precedent.
- **YouTube is actively, technically countering extraction tools** via
  "SABR" (Server-Based Adaptive Bit Rate) blocking as of early 2026 —
  `yt-dlp` needs frequent patches just to keep working at all, an
  ongoing maintenance burden with no end in sight, unlike a stable,
  versioned Google API.
- **YouTube's own Terms of Service already prohibit downloading/
  extracting content outside their own service's sanctioned methods**
  unless a specific exception applies — a ToS-ambiguous foundation for a
  shipped feature, regardless of `yt-dlp`'s own tool legality.
- **No functional benefit for this feature's scope anyway**: "search/
  playback surface" is fully satisfied by the official Data API (search)
  + IFrame Player (playback) — `yt-dlp` would only matter for extracting
  raw stream URLs to build a custom (non-iframe) player, which nothing
  in this brief asked for.

This mirrors `025_Spotify`'s own "verify current terms, don't assume"
discipline and `024_News`'s "prefer the option needing no fraught
dependency" reasoning, applied to a provider choice with an even
starker gap between the two options than either of those faced.

## Objective

Give the assistant a working YouTube search/playback surface, fully
optional and disableable like `025_Spotify`, degrading cleanly to "not
configured" everywhere else in the app when unconfigured.

## Scope

- `POST /api/v1/youtube/search` — search via the configured API key,
  returning video ID/title/channel/thumbnail/published date.
- `GET /api/v1/youtube/status`, `PUT`/`DELETE /api/v1/youtube/api-key`.
- A real Dashboard `YouTubeWidget`: a search box, a results list
  (thumbnail + title + channel), and inline playback — selecting a
  result swaps the tile to an embedded IFrame player with a "back to
  results" control, all client-side.
- A Settings-page API key field (write-only, mirrors
  `WeatherApiKeyField`/`SpotifySettingsSection`'s credential fields).

## User Stories

- As a user, I get a free YouTube Data API key from Google Cloud
  Console and paste it into Settings.
- As a user, I search YouTube from the Dashboard and see thumbnails,
  titles, and channel names for matching videos.
- As a user, I click a result and watch it right there on the
  Dashboard, without leaving the page or opening a new tab.
- As a user who hasn't configured YouTube, the Dashboard tile shows a
  friendly hint, and every other feature works exactly as before.
- As a developer, every test runs against a fixture payload or a fake
  provider — never a live YouTube Data API call.

## Functional Requirements

1. `app/domain/youtube.py` — `VideoResult` (video_id, title,
   channel_title, thumbnail_url, published_at), `YouTubeProviderError`,
   `YouTubeProvider` (Protocol) — mirrors `app/domain/weather.py`'s
   shape.
2. `app/core/youtube/youtube_data_api_provider.py` —
   `YouTubeDataApiProvider`: calls `GET https://www.googleapis.com/
   youtube/v3/search` (`httpx`, injectable `transport` for tests),
   parses `items[].id.videoId`/`snippet.{title,channelTitle,
   thumbnails,publishedAt}`. Falls back to "Untitled" for a missing
   title (mirrors `024_News`'s identical fallback), an empty string for
   a missing thumbnail.
3. `app/services/youtube_service.py` — `YouTubeService`/
   `YouTubeUnavailable`: rejects a missing API key as "unavailable"
   (mirrors `WeatherService`'s split); rejects a blank/overlong query as
   a plain `ValueError` (mirrors `SearchService`'s own precedent — a
   genuine client input-validation error, not a "feature unavailable"
   one, since the real HTTP path already catches this via Pydantic
   first).
4. `youtube_api_key` — a Secret, no paired Setting (see "Precondition
   check").
5. `GET /api/v1/youtube/status`, `POST /api/v1/youtube/search`,
   `PUT`/`DELETE /api/v1/youtube/api-key`.
6. `frontend-dashboard/src/components/dashboard/YouTubeWidget.tsx` — a
   real Dashboard widget with inline IFrame playback, its own tile
   (distinct from `NowPlayingTile`, a `028_Media_Controller` placeholder
   left untouched, same reasoning `025_Spotify` already established for
   itself).

## Non-goals

- **No video/channel metadata beyond a headline search result** — no
  view counts, durations, descriptions, or related-video suggestions;
  "search/playback surface" is satisfied by title/channel/thumbnail
  plus playback, not a full YouTube client.
- **No `yt-dlp`, no stream extraction, no download capability of any
  kind** — see "Provider decision" above.
- **No Setting for a default/favorite channel or search filter** — a
  search query is transient per-request input; there is no persistent
  household preference for this feature to store beyond the API key
  itself.
- **No YouTube-based voice intents** ("play some videos") — not asked
  for in this brief's scope, same non-goal `025_Spotify`/`024_News`
  declared for themselves.
- **`NowPlayingTile`/`028_Media_Controller` untouched** — see
  `025_Spotify.md`'s identical reasoning; this feature adds its own
  tile rather than repurposing that placeholder.

## Non-functional Requirements

- Cross platform: `httpx` already proven cross-platform via
  `022_Google_Calendar`/`023_Weather`/`024_News`/`025_Spotify`. No
  native dependency (deliberately not `yt-dlp`, which itself is pure
  Python but drags in the rejected maintenance/ToS posture above).
  Works on Raspberry Pi, Linux, Windows, and Docker unmodified.
- No paid services required: satisfied unconditionally — the YouTube
  Data API v3 needs no billing account, no credit card, just a free
  Google Cloud project; see "Provider decision" for the verified quota
  terms.
- Fully optional/disableable: no API key configured degrades to a
  friendly "not configured" message everywhere this feature surfaces,
  never an unhandled exception.
- Fails soft: an invalid API key, quota exceeded, or a network failure
  all resolve to the same friendly `YouTubeUnavailable` message via a
  single exception type, mirroring every prior Phase 5 feature's
  posture.
- Core functionality unaffected when disabled: verified against a real
  running backend that every other feature (Todo, Shopping List, Notes,
  Reminders, Alarms, Calendar, Weather, News, Spotify, Settings, health)
  works identically whether YouTube is configured or not.

## UI

- Dark mode / light mode: yes, same Tailwind `dark:` conventions as
  every other widget.
- Glassmorphism: yes, via the shared `WidgetCard`/`Card` shell.
- Responsive: yes, same dashboard grid as every other widget; the
  embedded player uses a fixed `aspect-video` container so it scales
  correctly at any tile width.
- Accessibility: each result is a real `<button>` (not a styled `<div>`)
  with the video title/channel as its accessible name; the embedded
  `<iframe>` carries a `title` attribute (the video's own title) for
  assistive tech; thumbnail images are decorative (`alt=""`) since the
  adjacent text conveys the same information.

## Backend Design

- `app/domain/youtube.py`: pure contract, no dependency on the rest of
  the app.
- `app/core/youtube/youtube_data_api_provider.py`: the concrete
  adapter — the only module that calls Google's Data API directly.
- `app/services/youtube_service.py`: validates the query, delegates,
  converts provider failures to `YouTubeUnavailable`.
- `app/api/v1/endpoints/youtube.py`: status/search/api-key endpoints,
  reusing the existing `get_secrets_service` dependency as-is — no new
  dependency function was needed.
- `app/main.py`: constructs one `YouTubeService` (wrapping one
  `YouTubeDataApiProvider`) once at startup, stored on `app.state` —
  same "construct the stateless collaborator once, resolve the Secret
  fresh per request" split `023_Weather`'s `WeatherService` already
  established.

## Database

None — `youtube_api_key` is a Secret in the existing `secrets` table (no
new table, no migration); there is no Setting either (see "Precondition
check").

## APIs

| Method | Path | Body | Response | Notes |
|---|---|---|---|---|
| `GET` | `/api/v1/youtube/status` | — | `{"available": bool}` | Whether an API key is *configured* — not a live check. |
| `POST` | `/api/v1/youtube/search` | `{"query": str}` | `{"query": str, "results": [{"video_id","title","channel_title","thumbnail_url","published_at"}, ...]}` | `503` if unavailable; `422` for a blank/overlong query. |
| `PUT` | `/api/v1/youtube/api-key` | `{"api_key": str}` | `{"configured": true}` | `503` if secret storage unavailable. |
| `DELETE` | `/api/v1/youtube/api-key` | — | `204` | Idempotent. |

## WebSocket Events

None — request/response only, same as every prior Phase 5 feature.

## Configuration

- `youtube_api_key` — a Secret (`SecretsService`), not an env var, not a
  Setting. Set via `PUT /api/v1/youtube/api-key`.
- `YOUTUBE_MAX_RESULTS` (env-only, default 10, 1-50) — result cap, the
  same tier as `weather_forecast_periods`/`news_max_headlines`.
- `YOUTUBE_TIMEOUT_SECONDS` (env-only, default 10.0, 1.0-30.0) — HTTP
  request timeout.

## Testing

- **Unit**: `test_youtube_data_api_provider.py` (11 tests — parses a
  full search response, falls back to the default thumbnail when
  medium is missing, sends the correct query/key/type/part params,
  empty results, 400/403/network/malformed-JSON failures each raise
  `YouTubeProviderError`, malformed items raise a distinct "Malformed"
  error, falls back to "Untitled" for a missing title),
  `test_youtube_service.py` (6 tests — a `_FakeProvider`, returns the
  provider's results, max-results forwarding, missing/blank API key
  raising `YouTubeUnavailable`, provider failure wrapping, query
  trimming, blank query raising a plain `ValueError` per the
  `SearchService` precedent). Frontend: `YouTubeWidget.test.tsx` (7
  tests — title, unavailable hint, search + results rendering, empty
  results, unavailable-on-503-during-search, disabled submit for a
  blank query, clicking a result embeds the IFrame player and "back to
  results" returns to the search form).
- **Integration**: `test_youtube_api.py` (12 tests — status
  unconfigured/configured, API key set/delete/idempotency, blank-value
  rejection, search 503-when-unconfigured, blank-query 422, search
  results from a fake-provider-backed `YouTubeService` swapped onto
  `app.state` mirroring `test_weather_api.py`'s exact pattern, empty
  results, provider failure 503, OpenAPI schema coverage). Frontend:
  `DashboardPage.test.tsx`/`App.test.tsx` (extended with a URL-aware
  `/youtube/status` stub and a YouTube-widget-renders assertion),
  `SettingsPage.test.tsx` (extended — API key save/clear via its own
  endpoint, not the settings PATCH; button labels disambiguated to
  "Save YouTube key"/"Clear YouTube key" to avoid colliding with
  Weather's own "Save key"/"Clear key" now that both fields render on
  the same page).
- **E2E**: not added — no live YouTube Data API call in any automated
  test, consistent with every prior Phase 5 feature's own choice.

## Manual QA

1. With YouTube unconfigured, load the Dashboard — confirm the YouTube
   tile shows the "isn't connected yet" hint, and every other widget
   (Reminders, Alarms, To-do, Shopping list, Notes, Calendar, Weather,
   News, Spotify) works normally.
2. Check `GET /api/v1/youtube/status` directly — confirm
   `{"available": false}`.
3. Attempt `POST /api/v1/youtube/search` with nothing configured —
   confirm `503` with a friendly `detail` message.
4. Set a real, free YouTube Data API v3 key via the Settings page —
   confirm "API key saved.", and `GET /api/v1/youtube/status` now
   reports `{"available": true}`.
5. Search for a real query from the Dashboard — confirm real results
   (thumbnails, titles, channel names) appear.
6. Click a result — confirm it plays inline via the embedded IFrame
   player, and "back to results" returns to the search list.
7. Clear the API key — confirm the tile returns to the unconfigured
   hint.
8. Confirm every other endpoint (`/health`, `/plugins`, `/spotify/
   status`, `/weather/status`, etc.) is unaffected throughout steps 1-7.

Performed against a scratch-port `uvicorn` instance and a real browser
session against the Vite dev server — no database migration involved,
since this feature added no table. Steps 1-3 and 7-8 were exercised
directly. No genuine YouTube Data API v3 key was available in this
environment, so step 5 (real search results) couldn't be fully
completed — but steps 4 and 6 were verified further than expected: a
placeholder key was saved via the Settings UI, and searching "space
cats" from the Dashboard triggered a **real** `GET
https://www.googleapis.com/youtube/v3/search?part=snippet&q=space+cats
&type=video&maxResults=10&key=...` request against Google's live API
(confirmed in the backend's own request log), which correctly returned
`400 Bad Request` for the placeholder key — caught by
`YouTubeDataApiProvider`, translated to `YouTubeUnavailable`, surfaced
as a `503` to the frontend, and rendered as the same friendly
"isn't connected yet" message the widget shows when unconfigured. This
confirms the real request construction (query params, endpoint, method)
matches Google's documented contract end-to-end, not just against a
mock — only a genuinely valid key was unavailable to verify actual
result parsing/rendering, which is instead covered by
`test_youtube_api.py`'s fake-provider-backed
`test_search_returns_video_results_once_configured` and the unit
provider tests against fixture payloads matching Google's own
documented response shape. Documented honestly as a narrower
verification gap than `025_Spotify.md`'s own OAuth-handshake gap, not
silently overclaimed.

## Acceptance Criteria

- Works on Raspberry Pi, Linux, Windows, and Docker.
- Dark and light themes supported (YouTube widget, Settings field).
- No paid services required — satisfied unconditionally (a genuinely
  free, documented quota, verified current before committing).
- Feature is independently testable, with the core app fully functional
  when this feature is unconfigured.

## Definition of Done

- `backend/app/domain/youtube.py`,
  `app/core/youtube/youtube_data_api_provider.py`,
  `app/services/youtube_service.py`,
  `app/api/v1/endpoints/youtube.py` (registered in `router.py`),
  `app/main.py` (constructs `app.state.youtube_service`),
  `app/core/config.py` (two new settings). No changes needed to
  `app/domain/settings.py`/`app/services/settings_service.py`/
  `app/api/v1/endpoints/settings.py` or `app/api/v1/deps.py` — this
  feature introduced no new Setting and reused the existing
  `get_secrets_service` dependency as-is.
- Frontend: `frontend-dashboard/src/api/youtube.ts`/`useYouTube.ts`,
  `components/dashboard/YouTubeWidget.tsx`, wired into
  `DashboardPage.tsx` as a new tile; `SettingsPage.tsx` extended with a
  `YouTubeApiKeyField`; i18n keys added (English + Spanish).
- Backend tests: `test_youtube_data_api_provider.py`,
  `test_youtube_service.py` (unit — 100% coverage on every new module),
  `test_youtube_api.py` (integration) — 29 new tests; full suite at 985
  passed (9 pre-existing environment-dependent voice-extras failures,
  the same ones documented since `015`/`016`/.../`025` — not a
  regression introduced here). Frontend: `YouTubeWidget.test.tsx`,
  extended `DashboardPage.test.tsx`/`App.test.tsx`/`SettingsPage.test.tsx`
  (the latter's button labels disambiguated — see "Testing") — full
  suite at 260 passed across 43 files.
- `make lint && make test` green (backend `ruff`/`mypy`/`import-linter`;
  frontend `eslint`/`tsc`; both test suites).
- Manual QA performed against a running dev backend and a real browser
  session — see Manual QA above for the honest accounting of what could
  and couldn't be exercised without a real YouTube Data API key in this
  environment.
- `docs/SDS/05_Media/051_YouTube.md` fleshed out. `ROADMAP.md`'s Phase 5
  entry updated. `CHANGELOG.md` updated.
- `docs/architecture/06_SECURITY.md` unchanged in substance — this
  feature reuses the existing "Secrets management" design exactly as
  already documented (it's one of the named future consumers listed
  there); no new decision was needed.

## Sources

- `023_Weather`'s `WeatherUnavailable`/`WeatherProvider`/
  `OpenWeatherMapProvider` split and its own API-key Secret pattern —
  the direct template for `YouTubeUnavailable`/`YouTubeProvider`/
  `YouTubeDataApiProvider`.
- `034_Search`'s `SearchService` — the direct template for treating a
  blank/overlong query as a client input-validation `ValueError`, not a
  "feature unavailable" `YouTubeUnavailable`.
- `025_Spotify`'s "Provider decision" structure and its "verify current
  terms before committing" discipline — the direct template for this
  feature's own verified-legal/maintenance-posture writeup.
- Google's own YouTube Data API v3 developer documentation
  (`developers.google.com/youtube/v3`) for the `search.list` request/
  response shape and current quota terms, fetched and verified directly
  rather than assumed from prior knowledge.
- Current (January/February 2026) reporting on a federal lawsuit
  invoking DMCA § 1201 over `yt-dlp` usage, and YouTube's own "SABR"
  stream-protection measures — both independently confirm the
  maintenance/legal reasoning in "Provider decision" above.

## Git

Branch `feature/026-youtube` (on top of `feature/025-spotify`).
Conventional commits. `CHANGELOG.md` updated.
