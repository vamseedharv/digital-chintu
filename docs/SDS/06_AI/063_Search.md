# 063 Search

Status: **implemented** — see
[docs/features/034_Search.md](../../features/034_Search.md) for the full
design rationale (the web-vs-in-app scope decision, the SearXNG provider
decision and its licensing/rate-limit analysis). This document is the
domain-area reference; the feature doc is the authoritative "why."

## Purpose

Give the assistant a real "search the web" capability — retrievable from
a spoken/typed "search for X" utterance via `015_Intent_Router`, and from
a Dashboard search box — backed by a provider that never requires a paid
subscription or API key. Closes Phase 3 (AI & Context).

## Context

Builds directly on `015_Intent_Router`: `search` is a new built-in intent
registered the same way `greeting`/`what_time_is_it`/`who_are_you` are,
via `IntentRouterService.register()` — no changes to the router's own
core. Deliberately independent of `016_Session_Memory`/`033_Context_Memory`
(no conversational history or durable facts are consulted for a search
query) and of Phase 4/5 (no reminders/notes/todos exist yet to search
over — see the feature doc's "Scope decision").

## User Stories

- As a user, "search for python asyncio" (or "look up"/"look for"/"google"
  ...) gets the top web result's title and a short snippet.
- As a user, the Dashboard's Search widget lets me type a query and see a
  short list of clickable results.
- As an operator who hasn't set up a search backend, everything still
  boots and responds gracefully — no crash, no exception, no confusing
  error.
- As a developer, every test in this feature runs without a live SearXNG
  instance or any real network call.

## Functional Requirements

1. `app/domain/search.py` — `SearchResult`, `SearchProviderError`,
   `SearchProvider` (Protocol).
2. `app/core/search/searxng_provider.py` — `SearxngSearchProvider`,
   calling a configured SearXNG instance's JSON search API.
3. `app/services/search_service.py` — `SearchService`: validates,
   delegates, raises `SearchUnavailable` for any failure mode (not
   configured, or the provider failed).
4. `app/services/builtin_intents.py` — the `search` intent: matches
   "search for"/"look up"/"look for"/"google" (never a bare "search" —
   would false-match "research"), extracts the query, returns the top
   result or a graceful fallback message.
5. `POST /api/v1/search`, `GET /api/v1/search/status`.
6. `frontend-dashboard/src/components/dashboard/SearchWidget.tsx` — a
   real Dashboard widget.

## Non-functional Requirements

- Cross platform — `httpx` is pure Python, no native dependency; works
  on Raspberry Pi, Linux, Windows, and Docker unmodified.
- No paid subscriptions — see the feature doc's "Provider decision" for
  the full licensing/rate-limit analysis (SearXNG, self-hostable, no API
  key, no query quota imposed by this platform).
- Offline-first where practical: not applicable to *live* web search
  itself (it inherently needs network to the configured provider), but
  the absence of network/configuration degrades gracefully rather than
  breaking the app.
- Fails soft: no configured provider, a timeout, an HTTP error, or a bad
  response body all resolve to the same friendly outcome, never an
  unhandled exception.

## UI

- Dark mode / light mode: yes, same Tailwind `dark:` conventions as every
  other widget.
- Glassmorphism: yes, via the shared `WidgetCard`/`Card` shell.
- Responsive: yes, same dashboard grid as every other widget.
- Accessibility: labelled search input (visually hidden `<label>`),
  `role="alert"`/`role="status"` for state changes, results rendered as
  real `<a>` links.

## Backend

- FastAPI: `app/api/v1/endpoints/search.py`.
- Clean Architecture: `app/domain/search.py` -> `app/services/
  search_service.py` (-> `app/core/search/searxng_provider.py`, the
  concrete adapter) -> consumed by `app/api/v1/endpoints/search.py` and
  `app/services/builtin_intents.py`.
- Service Layer: `SearchService`.
- Repository Layer: none — search has no persistence (see Database).

## Database

None. See `docs/features/034_Search.md`'s own Database section.

## APIs

| Method | Path | Body | Response |
|---|---|---|---|
| `GET` | `/api/v1/search/status` | — | `{"available": bool}` |
| `POST` | `/api/v1/search` | `{"query": str}` (1-200 chars) | `{"query": str, "results": [{"title", "url", "snippet"}, ...]}` (`503` if unavailable) |

## WebSocket Events

None — request/response only.

## Configuration

`SEARCH_PROVIDER_URL` (unset by default — search disabled),
`SEARCH_MAX_RESULTS` (default 5), `SEARCH_TIMEOUT_SECONDS` (default 5.0).
All env-only, not DB-overridable — see the feature doc's Configuration
section.

## Testing

- **Unit**: `tests/unit/test_searxng_provider.py`,
  `test_search_service.py`, `test_builtin_intents.py` (extended).
  Frontend: `SearchWidget.test.tsx`.
- **Integration**: `tests/integration/test_search_api.py`,
  `test_intent_api.py` (one assertion updated). Frontend:
  `DashboardPage.test.tsx` (extended).
- **E2E**: not added — see the feature doc's Testing section for why.

## Manual QA

See `docs/features/034_Search.md`'s own Manual QA checklist — the same
four steps, not duplicated here.

## Claude Code Prompt

Implement this feature end-to-end without breaking previous features.
Update tests, documentation, changelog, and provide a conventional commit
message. *(Fulfilled — see `docs/features/034_Search.md`, Status: Done.)*

## Definition of Done

Production-ready: implemented, tested (100% coverage on every new
backend module), documented, and verified against a running dev backend
— see `docs/features/034_Search.md`'s own Definition of Done for the
complete file list and verification results.
