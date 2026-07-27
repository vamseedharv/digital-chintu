# 051 YouTube

Status: **implemented** — see
[docs/features/026_YouTube.md](../../features/026_YouTube.md) for the
full design rationale (the secrets-reuse precondition check, and the
Data-API-v3-vs-yt-dlp provider analysis, including a verified 2026
lawsuit/technical-blocking case against yt-dlp). This document is the
domain-area reference; the feature doc is the authoritative "why."

## Purpose

Give the assistant a search/playback surface for YouTube content,
visible and playable on the Dashboard, with a genuinely free, documented
API quota. Fourth Phase 5 (Media & Info) feature, after `050_Spotify`.

## Context

The brief's precondition asked whether this feature needs to reuse
`053_Weather`'s secrets storage (`SecretsService`) if using the YouTube
Data API — it does: `youtube_api_key` is a Secret, the same write-only
shape `053_Weather`'s own API key already established. Unlike Weather,
there is no paired Setting — a search query is per-request input, not a
stored household preference, so the API key is this feature's entire
configuration surface. `yt-dlp` (stream extraction) was considered and
explicitly rejected — see the feature doc's "Provider decision" for the
verified 2026 DMCA-lawsuit and YouTube-side technical-blocking reasons.

## User Stories

- As a user, I get a free YouTube Data API key from Google Cloud
  Console and paste it into Settings.
- As a user, I search YouTube from the Dashboard and click a result to
  watch it right there, via an embedded player.
- As a user who hasn't configured YouTube, the Dashboard tile shows a
  friendly hint, and every other feature works exactly as before.
- As a developer, every test runs against a fixture payload or a fake
  provider — never a live YouTube Data API call.

## Functional Requirements

1. `app/domain/youtube.py` — `VideoResult`, `YouTubeProviderError`,
   `YouTubeProvider` (Protocol).
2. `app/core/youtube/youtube_data_api_provider.py` —
   `YouTubeDataApiProvider`: calls the official `search.list` endpoint
   (`httpx`, injectable `transport` for tests).
3. `app/services/youtube_service.py` — `YouTubeService`: resolves the
   API key, delegates, raises `YouTubeUnavailable` for any failure mode
   (not configured, or the provider fetch failed).
4. `youtube_api_key` — a Secret, no paired Setting (a search query is
   per-request input, not stored configuration).
5. `GET /api/v1/youtube/status`, `POST /api/v1/youtube/search`,
   `PUT`/`DELETE /api/v1/youtube/api-key`.
6. `frontend-dashboard/src/components/dashboard/YouTubeWidget.tsx` — a
   real Dashboard widget: search box, results list, and inline playback
   via the official IFrame Player API embedded directly in the tile —
   no backend involvement for playback itself.

## Non-functional Requirements

- Cross platform — `httpx` is pure Python, no native dependency; works
  on Raspberry Pi, Linux, Windows, and Docker unmodified. Deliberately
  not `yt-dlp` — see the feature doc's own reasoning.
- No paid subscriptions — satisfied unconditionally: the YouTube Data
  API v3 needs no billing account, just a free Google Cloud project and
  a documented free daily quota.
- Offline-first where practical: not applicable to the live
  search/playback calls themselves, but their absence degrades
  gracefully.
- Fails soft: no configured key, an invalid key, quota exceeded, or a
  network failure all resolve to a friendly outcome, never an
  unhandled exception.

## UI

- Dark mode / light mode: yes, same Tailwind `dark:` conventions as
  every other widget.
- Glassmorphism: yes, via the shared `WidgetCard`/`Card` shell.
- Responsive: yes, same dashboard grid as every other widget; the
  embedded player uses a fixed `aspect-video` container.
- Accessibility: each result is a real `<button>` with the video title/
  channel as its accessible name; the embedded `<iframe>` carries a
  `title` attribute.

## Backend

- FastAPI: `app/api/v1/endpoints/youtube.py`.
- Clean Architecture: `app/domain/youtube.py` -> `app/services/
  youtube_service.py` (-> `app/core/youtube/youtube_data_api_provider.py`,
  the concrete adapter) -> consumed by
  `app/api/v1/endpoints/youtube.py`.
- Service Layer: `YouTubeService`.
- Repository Layer: none — the API key goes through the existing
  `SecretsRepository`/`SecretsService`; search results have no
  persistence.

## Database

None. `youtube_api_key` is a Secret in the existing `secrets` table —
see the feature doc's own Database section.

## APIs

| Method | Path | Body | Response |
|---|---|---|---|
| `GET` | `/api/v1/youtube/status` | — | `{"available": bool}` |
| `POST` | `/api/v1/youtube/search` | `{"query": str}` | `{"query": str, "results": [{"video_id","title","channel_title","thumbnail_url","published_at"}, ...]}` (`503` if unavailable) |
| `PUT` | `/api/v1/youtube/api-key` | `{"api_key": str}` | `{"configured": true}` |
| `DELETE` | `/api/v1/youtube/api-key` | — | `204` |

## WebSocket Events

None — request/response only.

## Configuration

`youtube_api_key` (Secret, no paired Setting), `YOUTUBE_MAX_RESULTS`
(default 10), `YOUTUBE_TIMEOUT_SECONDS` (default 10.0) — the latter two
env-only, not DB-overridable. See the feature doc's Configuration
section.

## Testing

- **Unit**: `tests/unit/test_youtube_data_api_provider.py`,
  `test_youtube_service.py`. Frontend: `YouTubeWidget.test.tsx`.
- **Integration**: `tests/integration/test_youtube_api.py`. Frontend:
  `DashboardPage.test.tsx`/`App.test.tsx`/`SettingsPage.test.tsx`
  (extended).
- **E2E**: not added — see the feature doc's Testing section for why.

## Manual QA

See `docs/features/026_YouTube.md`'s own Manual QA checklist — the same
steps, not duplicated here, including the note that a placeholder key
did trigger a real request against Google's live YouTube Data API
(confirmed via the backend's own request log, correctly rejected and
handled gracefully), while actual result parsing/rendering — requiring
a genuinely valid key, unavailable in this environment — was instead
verified via the fake-provider-backed integration test suite.

## Claude Code Prompt

Implement this feature end-to-end without breaking previous features.
Update tests, documentation, changelog, and provide a conventional commit
message. *(Fulfilled — see `docs/features/026_YouTube.md`, Status: Done.)*

## Definition of Done

Production-ready: implemented, tested (100% coverage on every new backend
module), documented, and verified against a running dev backend — see
`docs/features/026_YouTube.md`'s own Definition of Done for the complete
file list and verification results, including the honest accounting of
what could and couldn't be exercised against the live YouTube Data API
in this environment.
