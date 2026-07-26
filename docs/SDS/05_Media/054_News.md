# 054 News

Status: **implemented** — see
[docs/features/024_News.md](../../features/024_News.md) for the full
design rationale (the secrets-reuse precondition check, and the RSS-vs-
paid-API provider analysis). This document is the domain-area reference;
the feature doc is the authoritative "why."

## Purpose

Give the assistant a headline feed from a user-supplied RSS/Atom feed
URL, visible on the Dashboard, with no API key or paid tier required at
all. Second Phase 5 (Media & Info) feature, after `053_Weather`.

## Context

The brief's precondition asked whether this feature needs to reuse
`053_Weather`'s secrets storage (`SecretsService`) — it doesn't, since an
RSS/Atom feed URL carries no credential of any kind (see the feature
doc's "Precondition check" for the explicit reasoning). Reuses
`008_Settings`'s DB-override mechanism for the feed URL (the same
clearable-Setting pattern `044_Calendar`/`053_Weather` already
established), and `044_Calendar`'s own bring-your-own-URL,
content-neutral design philosophy — this app doesn't hardcode or default
to any specific news source.

## User Stories

- As a user, I paste an RSS/Atom feed URL into Settings and see its
  latest headlines on the Dashboard.
- As a user, I click a headline and it opens the full article at the
  source, in a new tab.
- As a user who hasn't configured a feed, the Dashboard tile shows a
  friendly hint, and every other feature works exactly as before.
- As a developer, every test runs against a fixture feed body or a fake
  provider — never a live RSS fetch.

## Functional Requirements

1. `app/domain/news.py` — `NewsHeadline`, `NewsProviderError`,
   `NewsProvider` (Protocol).
2. `app/core/news/rss_provider.py` — `RssNewsProvider`: fetches a feed
   over HTTP (`httpx`, injectable `transport` for tests) and parses it
   with `feedparser` (BSD-2-Clause). Skips entries with no link, falls
   back to "Untitled" for a missing title, raises `NewsProviderError`
   only when the body is completely unparseable.
3. `app/services/news_service.py` — `NewsService`: resolves the feed
   URL, delegates, raises `NewsUnavailable` for any failure mode (not
   configured, or the feed fetch/parse failed).
4. `news_feed_url` — a new DB-overridable Setting, clearable back to
   `null` (reusing `044_Calendar`'s/`053_Weather`'s exact pattern). No
   paired Secret — a feed URL is not a credential.
5. `GET /api/v1/news/status`, `GET /api/v1/news/headlines`.
6. `frontend-dashboard/src/components/dashboard/NewsWidget.tsx` — a real
   Dashboard widget: headline list, each a link opening the source
   article in a new tab (`rel="noopener noreferrer"`).

## Non-functional Requirements

- Cross platform — `feedparser` is pure Python, no native dependency;
  works on Raspberry Pi, Linux, Windows, and Docker unmodified.
- No paid subscriptions — satisfied unconditionally: RSS/Atom feeds
  need no API key, no account, no billing relationship with any third
  party.
- Offline-first where practical: not applicable to the live fetch
  itself, but its absence degrades gracefully.
- Fails soft: no configured URL, an HTTP error, or a completely
  malformed feed body all resolve to a friendly outcome, never an
  unhandled exception. A feed with zero entries is a valid, non-error
  empty result.

## UI

- Dark mode / light mode: yes, same Tailwind `dark:` conventions as
  every other widget.
- Glassmorphism: yes, via the shared `WidgetCard`/`Card` shell.
- Responsive: yes, same dashboard grid as every other widget.
- Accessibility: each headline is a real `<a>` element, always paired
  with `target="_blank"` + `rel="noopener noreferrer"`.

## Backend

- FastAPI: `app/api/v1/endpoints/news.py`.
- Clean Architecture: `app/domain/news.py` -> `app/services/
  news_service.py` (-> `app/core/news/rss_provider.py`, the concrete
  adapter) -> consumed by `app/api/v1/endpoints/news.py`.
- Service Layer: `NewsService`.
- Repository Layer: none — headlines have no persistence; the one piece
  of state (the feed URL) lives in the existing `SettingsRepository`.

## Database

None. `news_feed_url` is a Setting, not a new table — see the feature
doc's own Database section.

## APIs

| Method | Path | Body | Response |
|---|---|---|---|
| `GET` | `/api/v1/news/status` | — | `{"available": bool}` |
| `GET` | `/api/v1/news/headlines` | — | `{"headlines": [{"title", "link", "published_at", "source", "summary"}, ...]}` (`503` if unavailable) |

## WebSocket Events

None — request/response only.

## Configuration

`news_feed_url` (Setting, DB-overridable, unset by default),
`NEWS_MAX_HEADLINES` (default 10), `NEWS_TIMEOUT_SECONDS` (default
10.0) — the latter two env-only, not DB-overridable. See the feature
doc's Configuration section.

## Testing

- **Unit**: `tests/unit/test_rss_provider.py`, `test_news_service.py`,
  extended `test_settings_service.py`. Frontend: `NewsWidget.test.tsx`.
- **Integration**: `tests/integration/test_news_api.py`, extended
  `test_settings_api.py`. Frontend: `DashboardPage.test.tsx`/
  `App.test.tsx`/`SettingsPage.test.tsx` (extended).
- **E2E**: not added — see the feature doc's Testing section for why.

## Manual QA

See `docs/features/024_News.md`'s own Manual QA checklist — the same
steps, not duplicated here.

## Claude Code Prompt

Implement this feature end-to-end without breaking previous features.
Update tests, documentation, changelog, and provide a conventional commit
message. *(Fulfilled — see `docs/features/024_News.md`, Status: Done.)*

## Definition of Done

Production-ready: implemented, tested (100% coverage on every new backend
module), documented, and verified against a running dev backend and a
real browser session — see `docs/features/024_News.md`'s own Definition
of Done for the complete file list and verification results.
