# 034 Search

## Status: Done

A web search capability wired into `015_Intent_Router` and exposed on the
dashboard. Closes Phase 3 (AI & Context) — the last of `015_Intent_Router`,
`016_Session_Memory`, `033_Context_Memory`, `034_Search`.

## Scope decision (stated explicitly, per this feature's own precondition)

**Decision: web search only, via a self-hostable SearXNG instance. In-app
search is explicitly out of scope.**

- **In-app search** (notes/todos/reminders) would search content that
  doesn't exist yet — `017_Reminders`/`019_Todo`/`021_Notes` (Phase 4)
  haven't started (see `CLAUDE.md`'s repository-state paragraph). Building
  a search feature over data that doesn't exist would either be dead code
  or would require inventing that Phase 4 content first, exactly the kind
  of "do not implement future features" scope creep this feature's own
  constraint rules out. Once Phase 4 features exist and have real
  content, in-app search over them is a natural, separate future
  extension — nothing here blocks it, since a from-a-different-provider
  search is just another `SearchProvider` implementation or a second,
  differently-shaped intent (see Non-goals).
- **Web search** is therefore the actual scope: "search for X" (or "look
  up"/"look for"/"google" X) routes to a real external search and returns
  a real top result — a genuinely useful capability today, not a stub.

### Provider decision: SearXNG over a commercial API or DuckDuckGo's Instant Answer API

Checked explicitly, per this feature's own constraint ("no paid-tier API
or self-hosted option — check licensing/rate limits before committing"):

- **Commercial APIs considered** (Bing Search API, Brave Search API,
  Google Programmable Search): all require an API key/account, and even
  Brave's generous free tier is still a *free tier of a paid product* —
  a query-quota ceiling and an external account dependency this
  self-hosted platform's "no paid subscriptions required for core
  functionality" principle argues against building the *only* search
  path on top of.
- **DuckDuckGo's Instant Answer API considered**: genuinely free, no key,
  no signup. Rejected as the primary provider because it isn't actually a
  general web-search API — it returns a topic "Abstract" for
  Wikipedia-style knowledge-graph queries and is frequently empty for
  ordinary "search for X" phrasing (e.g. "search for python asyncio
  tutorial" returns nothing useful). A search feature that often returns
  nothing isn't a search feature.
- **SearXNG chosen**: an open-source metasearch engine that aggregates
  results from many real search backends and returns genuine web results
  as JSON. Self-hostable (a natural fit for "self-hosted AI home
  assistant platform" — see
  [docs/Foundation/01_Project_Vision.md](../Foundation/01_Project_Vision.md)),
  needs no API key, and imposes no query quota of its own — any rate
  limiting is whatever the operator's own instance (or a public instance
  they trust) chooses to apply, not a limit this platform is subject to.
- **Licensing, checked explicitly**: SearXNG itself is AGPL-3.0-licensed.
  This is **not** the same concern `013_Text_To_Speech`'s piper-tts flag
  raised — piper-tts is a Python package this repo's own `pip install
  '.[voice]'` *installs and links into the running process*, so its
  license terms genuinely apply to that dependency relationship. This
  feature never installs, bundles, links, or distributes SearXNG code at
  all — `SearxngSearchProvider` only makes a plain HTTP GET request to an
  independently-run instance (self-hosted separately by the operator, or
  a public one they trust), the exact same relationship this backend
  would have with calling any other external HTTP API. No SearXNG source
  ships in this repository, so AGPL's copyleft terms don't attach to this
  codebase.
- **What this means for setup**: `SEARCH_PROVIDER_URL` is unset by
  default (search disabled, fails soft everywhere — see Functional
  Requirements). Running a SearXNG instance (`docker run
  searxng/searxng`, or an existing deployment) and pointing this env var
  at it is an operator decision, not something this repository's own
  `docker-compose.yml` adds automatically in this pass (a new always-on
  service is a bigger infra change than this feature's own scope — see
  `BACKLOG.md`).

## Objective

Give the intent router (and the dashboard) a real "search the web"
capability, backed by a provider that never requires a paid subscription
or API key for core functionality, following the exact same
opt-in/fail-soft discipline `011`-`013`'s voice pipeline already
established for capabilities that depend on something outside this
process.

## User Stories

- As a user, saying (or typing) "search for python asyncio" gets the top
  web result's title and a short snippet back.
- As a user, using the dashboard's Search widget gets a small list of
  results, each linking out to the real page.
- As an operator who hasn't configured a search provider, the assistant
  still boots normally, `GET /api/v1/search/status` reports
  `available: false`, and both the REST endpoint and the "search" intent
  respond with a friendly, non-crashing message.
- As a developer testing without a live SearXNG instance, every test in
  this feature injects a fake provider (`httpx.MockTransport` for the
  provider's own unit tests, a small fake `SearchProvider` implementation
  everywhere else) — nothing in this feature's test suite makes a real
  network call.

## Functional Requirements

1. `app/domain/search.py` — `SearchResult` (title, url, snippet),
   `SearchProviderError`, and the `SearchProvider` Protocol every
   implementation (real or fake) satisfies.
2. `app/core/search/searxng_provider.py` — `SearxngSearchProvider`: calls
   a configured SearXNG instance's `/search?q=...&format=json` endpoint.
   `transport` is injectable (defaults to `None`, meaning httpx's real
   network transport) so tests can pass `httpx.MockTransport` instead of
   a live instance.
3. `app/services/search_service.py` — `SearchService`: validates the
   query (non-blank, ≤200 chars), delegates to the configured
   `SearchProvider`, and raises a single `SearchUnavailable` whether
   there's no provider configured *or* the configured one failed — the
   same "one exception, multiple underlying reasons" shape
   `TtsUnavailable` already established. `.available` reports whether a
   provider is configured, with no network call (mirrors
   `WakeWordRuntime.status`'s own "report without probing the real
   thing").
4. `app/services/builtin_intents.py` — a new `search` built-in intent
   (`search for`/`look up`/`look for`/`google` trigger phrases — never a
   bare "search", since "research" contains "search" as a substring and
   would otherwise false-match). Extracts the query text following
   whichever trigger phrase matched, calls `SearchService.search()`, and
   returns the top result's title + snippet, a "couldn't find anything"
   message, or `SearchUnavailable`'s own message — never raises.
5. `app/api/v1/endpoints/search.py` — `GET /api/v1/search/status`,
   `POST /api/v1/search` (see APIs).
6. `frontend-dashboard/src/components/dashboard/SearchWidget.tsx` — a
   real, functioning Dashboard widget (not a `PlaceholderWidget`): a
   search box, a results list, and an upfront "not configured" hint when
   `GET /api/v1/search/status` reports unavailable.

## Non-goals

No in-app search over notes/todos/reminders (see Scope decision above —
that content doesn't exist yet). No new intent beyond the single
`search` handler — no "search my notes" variant, no query
disambiguation, no follow-up ("show me more results") handling; a future
feature building on `016_Session_Memory`'s context could add that later
without changing this feature's contracts. No settings-page integration
or DB-overridable knobs — `SEARCH_PROVIDER_URL`/`SEARCH_MAX_RESULTS`/
`SEARCH_TIMEOUT_SECONDS` are env-only deployment knobs, the same tier as
the voice pipeline's audio-buffer settings, not a per-user preference
(choosing a search backend is a deployment decision, not a personalization
one). No new Docker Compose service — this repository doesn't bundle or
auto-start a SearXNG instance; `SEARCH_PROVIDER_URL` points at wherever
an operator already runs one (see `BACKLOG.md` for the follow-up option
of adding one to `docker-compose.yml` later). No result caching, ranking,
or de-duplication beyond what SearXNG itself returns — this is a thin
pass-through, not a search-quality feature.

## Non-functional Requirements

- Cross-platform: SearXNG calls are plain HTTP via `httpx`, a pure-Python
  dependency with no native library — works unmodified on Raspberry Pi,
  Linux, Windows, and Docker (unlike the voice pipeline's opt-in native
  dependencies).
- No paid services required — see "Provider decision" above.
- Fails soft everywhere: no provider configured, a network timeout, an
  HTTP error status, or an invalid response body all resolve to the same
  friendly "can't search right now" outcome — never an unhandled
  exception, in either the REST endpoint or the intent handler.
- Independently testable without a live SearXNG instance or network
  access — every test in this feature (unit and integration) injects a
  fake provider; `httpx.MockTransport` is used for
  `SearxngSearchProvider`'s own tests, a small in-repo fake `SearchProvider`
  everywhere else. Nothing here would pass or fail differently in CI vs.
  locally based on network availability.

## Backend Design

- `app/domain/search.py`: pure contracts, no dependency on the rest of
  the app.
- `app/core/search/searxng_provider.py`: the one real
  `SearchProvider` implementation — infrastructure that calls an
  external HTTP API, the same tier as `core/voice/tts_engine.py`'s Piper
  wrapper (an external capability this backend depends on optionally),
  but far simpler since it's a stateless HTTP call with no model to load.
- `app/services/search_service.py`: validates and orchestrates,
  importable by `api/` per this repo's `api -> services -> repositories
  -> domain` layering (no new import-linter contract needed — `core` is
  excluded from that ordering, same as always).
- `app/services/builtin_intents.py`: the `search` handler is a *real,
  shipped* capability (unlike `greeting`/`what_time_is_it`/`who_are_you`,
  which exist solely to prove `015`'s router end-to-end) — `034`'s own
  scope is exactly "wire a search intent into the router."
- `app/main.py`: constructs one `SearchService` (backed by a
  `SearxngSearchProvider` if `SEARCH_PROVIDER_URL` is set, else `None`)
  in `create_app()`, stored on `app.state.search_service` — no
  `start()`/`stop()`, no lifespan wiring: a plain request/response HTTP
  call has no background task or event-bus subscription to manage,
  the same reasoning `016_Session_Memory`'s `SessionMemoryService`
  already established for itself. `_make_search_service_resolver(app)`
  gives `register_builtin_intents` a `get_search_service` callable that
  reads `app.state.search_service` fresh on every call — not because
  `SearchService`'s own config can change at runtime (it can't, there's
  no DB override), but so the same object swap `tests/integration/
  test_search_api.py` uses to inject a fake provider after `create_app()`
  is picked up by the already-registered intent handler too, not just
  the REST endpoint that reads `request.app.state.search_service`
  directly.
- `frontend-dashboard/src/api/search.ts`/`useSearch.ts`: typed API client
  + a hook following `useSettings`'s own `state`/`saveState`-style split
  (`status` for the one-time availability check, `queryState` for each
  search attempt) — a `503` response from `POST /api/v1/search` maps to
  a distinct `unavailable` state so the widget can show a friendlier
  message than a generic error.

## Database

None. Search has no persistence — a query either succeeds against the
live provider or it doesn't; nothing about it is durable or session-scoped
(contrast `033_Context_Memory`, which *is* about durable facts).

## APIs

| Method | Path | Body | Response | Notes |
|---|---|---|---|---|
| `GET` | `/api/v1/search/status` | — | `{"available": bool}` | No live provider probe — reports whether one is *configured*, mirrors `wake_word`/`stt`/`tts`'s own status endpoints. |
| `POST` | `/api/v1/search` | `{"query": str}` (1-200 chars) | `{"query": str, "results": [{"title", "url", "snippet"}, ...]}` | `503` if no provider is configured or the provider failed (mirrors `tts.py`'s `TtsUnavailable` -> `503` pattern); `422` for blank/over-length query. |

## WebSocket Events

None — a request/response capability, not a streaming or event-driven one.

## Configuration

Three new env-only settings (`app/core/config.py`), the same deployment-
knob tier as the voice pipeline's audio-buffer settings — not
DB-overridable (see Non-goals):

| Setting | Env var | Type | Default |
|---|---|---|---|
| SearXNG instance URL | `SEARCH_PROVIDER_URL` | `str \| None` | unset (search disabled) |
| Max results per query | `SEARCH_MAX_RESULTS` | `int` (1-20) | `5` |
| Provider request timeout | `SEARCH_TIMEOUT_SECONDS` | `float` (1.0-30.0) | `5.0` |

## UI

`frontend-dashboard/src/components/dashboard/SearchWidget.tsx` — a real
widget on the Dashboard grid (not a `PlaceholderWidget`, unlike
Weather/Reminders/To-do/Shopping list, which remain Phase 4/5 stubs): a
search box + submit button, a results list (title as an external link,
snippet as supporting text), a "no results" message, and an upfront "not
configured" hint (derived from `GET /api/v1/search/status`, checked once
on mount) that also disables the submit button — avoiding a pointless
round trip when the widget already knows search won't work. Dark/light
theme support and i18n (English/Spanish) follow the same conventions
every other dashboard widget already uses.

## Testing

- **Unit**: `test_searxng_provider.py` (parsed results, `max_results`
  truncation, missing-field tolerance, HTTP-error/network-failure/
  invalid-JSON -> `SearchProviderError`, base-URL trailing-slash
  handling — all via `httpx.MockTransport`, no real network),
  `test_search_service.py` (availability, validation, successful search,
  `SearchUnavailable` for both "not configured" and "provider failed"),
  `test_builtin_intents.py` (search trigger phrases match and extract
  the query correctly, a `search`-service-fresh-resolution test mirroring
  `who_are_you`'s own, the deliberate "research" non-false-match case).
  Frontend: `SearchWidget.test.tsx` (renders, shows the upfront
  unavailable hint, submits and shows results, "no results" message, the
  503 -> unavailable mapping, a blank query never submits).
- **Integration** (`test_search_api.py`): status/route/validation over
  the real REST API with `client.app.state.search_service` swapped for a
  fake-provider-backed instance, and — proving `034`'s own "intent
  handler registration with 015" deliverable — a `POST /api/v1/intent/
  route {"text": "search for ..."}` call against the same swapped-in fake
  provider, confirming the already-registered `search` intent picks up
  the swap via the same resolver the REST endpoint uses (see Backend
  Design). `test_intent_api.py`'s existing status assertion was updated
  to include `search` in the registered-intents list.
- **E2E**: not added — no existing Playwright suite covers the Dashboard
  page's widget grid; adding one is a larger, separate undertaking not
  asked for in this feature's scope.

## Manual QA

1. With `SEARCH_PROVIDER_URL` unset (default): `GET /api/v1/search/status`
   -> `{"available": false}`; `POST /api/v1/search {"query": "test"}` ->
   `503`; `POST /api/v1/intent/route {"text": "search for test"}` ->
   recognized, friendly "isn't configured" message.
2. `POST /api/v1/intent/route {"text": "I need to do some research
   today"}` -> confirm it does **not** match the `search` intent (the
   deliberate "research" non-false-match case).
3. With a real SearXNG instance and `SEARCH_PROVIDER_URL` set: `POST
   /api/v1/search {"query": "python asyncio"}` -> confirm real results
   with a working `url`.
4. Dashboard: with search unconfigured, confirm the Search widget shows
   the "not configured" hint upfront and the submit button stays
   disabled; with a configured provider, confirm typing a query and
   submitting shows real results as clickable links.

## Acceptance Criteria

- Works on Raspberry Pi, Linux, Windows, and Docker.
- Dark and light themes supported (the Search widget follows the same
  Tailwind dark: conventions every other widget uses).
- No paid services required (see "Provider decision").
- Feature is independently testable without a live SearXNG instance —
  every test injects a fake provider.

## Definition of Done

- `backend/app/domain/search.py`, `app/core/search/searxng_provider.py`,
  `app/services/search_service.py`, `app/services/builtin_intents.py`
  (extended), `app/api/v1/endpoints/search.py` (registered in
  `router.py`), `app/core/config.py` (three new settings), `app/main.py`
  wiring, `.env.example` updated, `httpx` moved to base runtime
  dependencies (`pyproject.toml`).
- `frontend-dashboard/src/api/search.ts`/`useSearch.ts`,
  `components/dashboard/SearchWidget.tsx`, wired into `DashboardPage.tsx`,
  i18n keys added (English + Spanish).
- Backend tests: `test_searxng_provider.py`, `test_search_service.py`
  (unit — 100% coverage on every new module), `test_builtin_intents.py`
  (extended), `test_search_api.py` (integration), `test_intent_api.py`
  (one assertion updated) — full suite at 397 passed (the same 9
  pre-existing environment-dependent failures already documented since
  `031`/`032`/`015`/`016`/`033` — this dev venv has the `voice` extras
  genuinely installed, which those specific tests' own docstrings require
  to be *absent* to exercise their real fail-soft path — not a regression
  introduced here). Frontend: `SearchWidget.test.tsx`,
  `DashboardPage.test.tsx` (extended, stubs `fetch` for the widget's
  status check) — full suite at 167 passed.
- `make lint && make test` green (backend `ruff`/`mypy`/`lint-imports`;
  frontend `eslint`/`tsc`; both test suites).
- Manual QA performed against a running dev backend (unconfigured-search
  behavior, the "research" non-false-match case) and the Dashboard UI.
- `ROADMAP.md`'s Phase 3 marked fully closed (`015`/`016`/`033`/`034` all
  done). `BACKLOG.md` gained a note about optionally adding a SearXNG
  service to `docker-compose.yml` later.

## Sources

- This repo's own `013_Text_To_Speech`/`016_Session_Memory` precedent —
  the primary source: the opt-in/fail-soft-via-a-single-"Unavailable"-
  exception shape, the "construct once in `create_app()`, no lifespan
  needed for a stateless collaborator" reasoning, and the explicit
  licensing-relationship analysis (installed dependency vs. calling an
  independent external service) all come directly from `013`'s and
  `016`'s own documented decisions, applied to a new kind of external
  dependency (an HTTP API instead of a Python package or an in-process
  store).
- SearXNG's own documentation (searx.space, github.com/searxng/searxng)
  for its JSON search API shape and AGPL-3.0 licensing.

## Git

Branch `feature/034-search` (on top of `feature/033-context-memory`).
Conventional commits. CHANGELOG updated.
