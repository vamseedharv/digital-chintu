# Roadmap

Strategic sequencing, organized around the existing
[docs/features/](docs/features) numbering (001–050) — that numbering already
encodes the intended build order from the original Foundation pack; this
groups it into phases and states what's actually done vs. open today. Not a
committed schedule with dates — see [BACKLOG.md](BACKLOG.md) for granular,
short-horizon items instead.

## Phase 0 — Foundation — ✅ Done, frozen at `v0.2.0`

`001_Project_Setup` through `009_Assistant_Onboarding`. Status reconciled
per-doc (see each file's own Status note). Frozen after two review passes
(UI-specific, then full architecture) with every approved, non-feature
finding fixed — see [CHANGELOG.md](CHANGELOG.md)'s `[0.2.0]` entry and
[REPO_HEALTH_REPORT.md](REPO_HEALTH_REPORT.md). **Confirmed closed as of
`009`'s completion**: every feature below is ✅ Done except `004`, whose two
narrow remaining items are now tracked in [BACKLOG.md](BACKLOG.md) and have
not blocked anything built since (007, 008, 009, or Phase 1's `010`) — they
don't gate Phase 2:

| Feature | Status |
|---|---|
| 001 Project Setup | ✅ Done |
| 002 Docker | ✅ Done (delivered under 001) |
| 003 CI/CD | ✅ Done (delivered under 001; CD itself still open) |
| 004 Backend Core | ⚠️ Mostly done (error-response format, request middleware still open — tracked in BACKLOG.md, not blocking) |
| 005 Frontend Framework | ✅ Done (application shell, routing, component library) |
| 006 Theme Engine | ✅ Core done (custom spacing scale and broader component library deferred to real UI features that need them) |
| 007 Dashboard | ✅ Done (added after the freeze — widget-hosting home screen, see docs/features/007_Dashboard.md) |
| 008 Settings | ✅ Done (added after the freeze — DB-backed app_name/default_theme overrides, first DB model + Alembic, see docs/features/008_Settings.md) |
| 009 Assistant Onboarding | ✅ Done (added after the freeze — first-run wizard, gated by a third Settings key (`onboarding_complete`), see docs/features/009_Assistant_Onboarding.md) |

## Phase 1 — Plugin Framework — ✅ Done

`010_Plugin_Framework`. The extension point (discovery mechanism, plugin
interface, dynamic router registration) is built — see
[docs/features/010_Plugin_Framework.md](docs/features/010_Plugin_Framework.md)
and [docs/architecture/05_PLUGIN_SDK.md](docs/architecture/05_PLUGIN_SDK.md).
Phase 8's `041_Home_Assistant`/`042_Device_Control` have since built
against this contract for real (and fixed two genuine gaps in it along
the way — see the SDK doc's "Learnings from 041_Home_Assistant"/
"Learnings from 042_Device_Control") — Phase 8 is now closed, see below.

## Phase 2 — Voice Pipeline — ✅ Done

`011_Wake_Word`, `012_Speech_To_Text`, `013_Text_To_Speech`,
`014_Conversation_UI`, `031_Voice_Settings`, and `032_Multilingual` are all
✅ Done (see [docs/features/011_Wake_Word.md](docs/features/011_Wake_Word.md)/
[012_Speech_To_Text.md](docs/features/012_Speech_To_Text.md)/
[013_Text_To_Speech.md](docs/features/013_Text_To_Speech.md)/
[014_Conversation_UI.md](docs/features/014_Conversation_UI.md)/
[031_Voice_Settings.md](docs/features/031_Voice_Settings.md)/
[032_Multilingual.md](docs/features/032_Multilingual.md)) — **Phase 2 is
now fully closed**. `014` adds the pipeline's first real-time WebSocket
(`GET /api/v1/ws/conversation`) and its first dashboard route
(`/conversation`), echoing transcripts back through TTS in lieu of a real
reply since `015_Intent_Router` hasn't started yet. `031` extends
`008_Settings`'s DB-override mechanism to the wake-word/STT knobs
`011`/`012` had left env-only, and gives all of `011`-`013`'s settings
(several already DB-backed but UI-less) a "Voice" section on the existing
Settings page. `032` closes the phase out: backend test coverage proving
`default_language` genuinely drives Whisper.cpp transcription for a second
verified language (Spanish, alongside English), plus this app's first
frontend i18n (`frontend-dashboard/src/i18n/`) — the whole dashboard UI,
not just the voice pipeline, now displays in the configured language, with
no separate "UI language" setting. Depends on OpenWakeWord / Whisper.cpp /
Piper (per [docs/Foundation/04_Tech_Stack.md](docs/Foundation/04_Tech_Stack.md)).

All three validated Raspberry Pi resource constraints early, as intended —
published/community numbers only (no physical Pi was available),
documented in
[docs/architecture/07_DEPLOYMENT.md](docs/architecture/07_DEPLOYMENT.md)'s
"Voice / Wake Word, Speech-to-Text & Text-to-Speech" section — and all
three shipped in a single **opt-in** `voice` dependency group precisely
because of that uncertainty, with a push-to-talk fallback always available
regardless of hardware. `012` and `013` were both built as consumers of
`011`'s design rather than requiring changes to it: `012` subscribes to
`011`'s wake-word event bus, `013` is a plain request-driven service any
future feature (including `012`'s own transcriptions, once `015` routes
them) can call — proving the extension points hold up in practice, not
just on paper.

`013` surfaced a real, non-technical trade-off worth carrying forward:
Piper's actively-maintained package is GPL-3.0-or-later (unlike the other
two ML dependencies, which are permissively licensed with only model
*weights* restricted) — flagged to and confirmed with the project owner
before integrating, mitigated by the same opt-in/never-bundled pattern
already used for OpenWakeWord's non-commercial model license. Worth
applying the same "surface licensing surprises before coding" discipline
to any future dependency in this pipeline (e.g. if a different/larger
Piper voice or an alternative TTS engine is considered later).

**Revisited well after Phase 2 closed, mid-Phase-9**: `051_Browser_Wake_Word`
(✅ Done — see
[docs/features/051_Browser_Wake_Word.md](docs/features/051_Browser_Wake_Word.md))
was requested directly by the user, not from a pre-numbered brief in this
roadmap's original sequence — the same "resolved ahead of/outside the
planned schedule" pattern `008_Settings`/`033_Context_Memory` already
established, just for a Phase 2 feature rather than a Phase 4 one.
Reverses `011`/`014`'s deliberate "no browser microphone access" non-goal:
a browser tab can now opt into local wake-word detection (`onnxruntime-web`
running the same openWakeWord models the server uses), motivated by this
app's own multi-client/cloud-hosting vision — a cloud-hosted or headless
backend has no physical mic of its own, so voice invocation from any
client needed the client's own mic, not the server's. Phase 2 remains
"✅ Done" — this is additive, not a reopening of `011`-`032`'s own scope.

## Phase 3 — AI & Context — ✅ Done

`015_Intent_Router` is ✅ Done (see
[docs/features/015_Intent_Router.md](docs/features/015_Intent_Router.md)) —
confirmed independent of Phase 2's voice-driven input, as anticipated
below: it accepts both `012`'s `TranscriptionEvent` bus (automatic) and a
direct `POST /api/v1/intent/route` text call (typed/manual), so it never
needed real audio hardware or the `voice` extras to build or test. Ships
with a small rule/keyword-based built-in intent set (`greeting`,
`what_time_is_it`, `who_are_you`) purely to prove the router end-to-end —
a documented, deliberate choice over an on-device LLM (resource footprint
on Pi was the deciding factor; see `015`'s own "Routing approach" section
for the full trade-off and recommendation to revisit once Phase 4/5
register enough real intents to need it).

`016_Session_Memory` is ✅ Done (see
[docs/features/016_Session_Memory.md](docs/features/016_Session_Memory.md)) —
a `SessionMemoryService` giving `015`'s router short-term conversational
context (recent turns + the last-matched intent, per session), so a
future Phase 4/5 handler can consult "what did we just talk about"
without every caller re-establishing it. Explicitly **in-memory,
per-process, TTL-evicted** — not the second real DB model/migration;
`016`'s own "Persistence decision" section reasons through why durable,
cross-session memory is a genuinely different feature — `033_Context_Memory`,
the correct future home for that.

`033_Context_Memory` is ✅ Done (see
[docs/features/033_Context_Memory.md](docs/features/033_Context_Memory.md)) —
the durable counterpart `016` deferred: a `context_facts` table
(`ContextMemoryRepository`/`ContextMemoryService`) storing user
preferences learned over time and recurring patterns, retrievable by the
intent router and other features needing personalization via a REST API
(`GET`/`PUT`/`DELETE /api/v1/context[/{key}]`). **This is the second real
DB model/migration, and it landed here, in Phase 3 — not in Phase 4**,
correcting that phase's own entry below (see `033`'s own "Precondition
check" section and [BACKLOG.md](BACKLOG.md)'s "Resolved ahead of
schedule" for the full reasoning, mirroring `008_Settings`' original
ahead-of-schedule call). Applies the data-minimization guidance in
[docs/architecture/06_SECURITY.md](docs/architecture/06_SECURITY.md):
bounded value sizes, no automatic bulk-copying from `016`'s conversation
history, and a "forget everything" capability.

`034_Search` is ✅ Done (see
[docs/features/034_Search.md](docs/features/034_Search.md)) — **closes
Phase 3**. A web search capability wired into `015`'s router (a new
`search` built-in intent — "search for"/"look up"/"look for"/"google") and
a real Dashboard search widget, backed by a self-hostable SearXNG
instance rather than a paid/free-tier commercial API or DuckDuckGo's
Instant Answer API (both considered and rejected — see `034`'s own
"Provider decision" for the full licensing/rate-limit analysis).
Deliberately **web search only** — in-app search over notes/todos/
reminders was explicitly ruled out of scope, since none of that Phase 4
content exists yet to search over (see `034`'s "Scope decision"). Opt-in
via `SEARCH_PROVIDER_URL` (unset by default, fails soft everywhere, same
discipline `011`-`013`'s voice pipeline established for its own optional
dependencies) — but unlike the voice pipeline, `httpx` is always a base
runtime dependency (no native library, no GPL/CC-NC licensing concern),
so there's no `pip install '.[voice]'`-style package opt-in, only a
configuration one.

## Phase 4 — Productivity — ✅ Done

`017_Reminders` is ✅ Done (see
[docs/features/017_Reminders.md](docs/features/017_Reminders.md)) — the
first Phase 4 feature, and confirmed the genuine "first" on two counts
this phase was always expected to claim (see `017`'s own "Precondition
check"): **the scheduler's first real job** (`backend/app/core/scheduler.py`,
wired since `001_Project_Setup`, idle until now — closing
[BACKLOG.md](BACKLOG.md)'s "Before Phase 4" tracked item) and the third
real database table, `reminders` (not the first — `008_Settings` and
`033_Context_Memory` already claimed that ahead of schedule, in Phase 0
and Phase 3 respectively; `017` reuses the same Alembic setup rather than
introducing anything new there). `reminders` is also this app's first
table with a surrogate integer primary key, since a reminder has no
natural unique key of its own.

A due-check sweep (not one APScheduler job per reminder) fires each due
reminder via a `NotificationSink` interface `029_Notifications`
(unstarted) will later implement for real — `017` ships a logging
stand-in in the meantime, the same "define the interface a later feature
implements, ship an honest stub now" discipline `034_Search` used for its
own provider abstraction. A real Dashboard `RemindersWidget` (list,
create, inline edit, complete, delete) replaces that widget's
placeholder. Verified against a real process restart that a scheduled
job and its due state both survive, not just against a test — see `017`'s
own Manual QA.

`018_Alarms` is also ✅ Done (see
[docs/features/018_Alarms.md](docs/features/018_Alarms.md)) — the fourth
real database table (`alarms`, straight-line Alembic continuation, no new
migration tooling) and a **second** recurring scheduler job
(`alarms-check-due`, alongside `017`'s `reminders-check-due`, on the same
shared scheduler instance — reusing infrastructure rather than
duplicating it, per this feature's own explicit scope). Unlike a
reminder's single absolute UTC instant, an alarm is a recurring
weekday/time-of-day schedule evaluated against the server/device's own
local wall clock (not UTC) — a deliberate design choice that resolves the
DST-transition requirement for free (see `018`'s own design-decision
section). Delivery reuses the same `NotificationSink` interface `017`
defined but adds a second, louder implementation
(`AlarmNotificationSink`): always logs, and additionally speaks via
`013`'s `TtsRuntime` plus a new local audio-playback capability
(`app/core/voice/audio_output.py`) when available. A real Dashboard
`AlarmsWidget` (list, create, inline edit, enable-toggle, delete, a
weekday-toggle recurrence editor) is a fresh grid tile — no prior
placeholder existed for alarms.

`019_Todo` is also ✅ Done (see
[docs/features/019_Todo.md](docs/features/019_Todo.md)) — the fifth real
database table (`todos`, straight-line Alembic continuation, no new
migration tooling), reusing `017`/`018`'s repository/service/API pattern
exactly. Unlike `017`/`018`, this feature explicitly does **not** add a
scheduler job or depend on `NotificationSink` — a to-do's optional due
date is for the user's own sorting/overdue display only, not an active
notification (a decision `017`'s own "Non-goals" section anticipated and
ruled out from its side already; see `019`'s own "Precondition check").
A real Dashboard `TodoWidget` (list, create, inline edit, complete,
delete, an "Overdue" badge for past-due incomplete items) replaces that
widget's placeholder — and, unlike `RemindersWidget`, doesn't poll: there
is no background process that could change a to-do item's state between
user actions, so refetching after each mutation is already complete.

`020_Shopping_List` is also ✅ Done (see
[docs/features/020_Shopping_List.md](docs/features/020_Shopping_List.md))
— the sixth real database table (`shopping_items`, straight-line Alembic
continuation, no new migration tooling), reusing `019_Todo`'s repository/
service/API *pattern* exactly, but explicitly **not** sharing `todos`'
table: a shopping item's shape (name + optional quantity) and a to-do
item's shape (title + optional due date) differ enough that a shared
"list item" model would mean dead-weight columns on every row — a
decision made explicitly, not by reflexively copy-pasting `019` (see
`020`'s own "Precondition check"). This is also the first feature since
`034_Search` to wire a real intent into `015_Intent_Router`:
"add X to the shopping list" creates a real item through the same
service a touch interaction would use, resolved via a fresh-DB-session-
per-call pattern (`app/main.py`'s `_make_add_shopping_item_resolver`)
mirroring `who_are_you`'s own `get_app_name` resolver, since (unlike
`search`) this intent has real DB-backed state to write. A real Dashboard
`ShoppingListWidget` (list, create, inline edit, check-off, delete)
replaces that widget's placeholder — unchecked items stay grouped above
checked ones rather than either group disappearing.

`021_Notes` is also ✅ Done (see
[docs/features/021_Notes.md](docs/features/021_Notes.md)) — the seventh
real database table (`notes`, straight-line Alembic continuation, no new
migration tooling), reusing `019_Todo`'s/`020_Shopping_List`'s
repository/service/API pattern exactly, with a genuinely simpler backend
footprint than any prior Phase 4 feature: no scheduler job, no
notification sink, no settings, no `app/main.py` changes at all. Its own
real design decision was how to handle in-app search now that
`034_Search` exists: rather than merging note results into `034`'s
already-shipped, web-only `SearchService`/`SearchWidget` — which `034`'s
own Non-goals had explicitly anticipated and left open either way — this
feature gave notes their own independent search, a plain `?q=` filter on
`GET /api/v1/notes` against the existing `title`/`body` columns, no
dedicated search index or schema change needed. The same discipline
`015_Intent_Router` established (not touching a previously-shipped
feature's behavior beyond what was actually asked) applied here to
`034_Search`'s widget. A real Dashboard `NotesWidget` (add form, live
search-as-you-type, inline edit, delete) is a brand-new tile — no prior
placeholder existed for notes.

`022_Google_Calendar` is also ✅ Done (see
[docs/features/022_Google_Calendar.md](docs/features/022_Google_Calendar.md))
— **the first feature needing OAuth against a third-party provider**, and
the brief was explicit that this arrives one phase early
([BACKLOG.md](BACKLOG.md) tracks "decide a secrets-management story
before Phase 5"). Rather than solving that story ad hoc or pulling it
forward, this feature scoped itself to Google Calendar's own read-only
"secret address in iCal format" feed — no OAuth client, no access/refresh
token, no user sign-in flow inside this app at all — reasoning through
why that's a meaningfully lower-sensitivity credential than an OAuth
token in the feature doc's own "Precondition check." The feed URL is
stored as a plain, DB-overridable Setting (`google_calendar_ics_url`,
reusing `008_Settings`'s mechanism exactly like `031_Voice_Settings`
did), **the first Setting genuinely needing "clear it back to unset"
semantics** — extending the `X_provided` clearable-optional-field pattern
`019_Todo`/`020_Shopping_List`/`021_Notes` established for table columns
to `SettingsUpdate` itself for the first time, plus a new
`SettingsRepository.delete()` method. `app/core/calendar/ics_provider.py`
parses the feed (`icalendar`, BSD) and expands `RRULE` recurrence
(`python-dateutil`, Apache-2.0/BSD-3-Clause — deliberately not the more
turnkey but LGPL-3.0 `recurring-ical-events`) into concrete upcoming
occurrences. A real Dashboard `CalendarWidget` (upcoming events list, a
per-event "Remind me" button) is a brand-new tile; "Remind me" reuses
`017_Reminders`'s existing `POST /api/v1/reminders` directly — zero
backend changes needed for that integration. `BACKLOG.md`'s
secrets-management item remains open and unresolved by this feature —
see its own annotation there. **This closes Phase 4.**

## Phase 5 — Media & Info

`023_Weather`, `024_News`, `025_Spotify`, `026_YouTube`, `027_Photo_Frame`,
`028_Media_Controller`. Each is a third-party integration — API keys/OAuth
handling needs a secrets story beyond plain `.env` (see
[docs/architecture/06_SECURITY.md](docs/architecture/06_SECURITY.md)).

`023_Weather` is ✅ Done (see
[docs/features/023_Weather.md](docs/features/023_Weather.md)) — the first
Phase 5 feature, and the one that resolves
[BACKLOG.md](BACKLOG.md)'s "decide a secrets-management story before
Phase 5" item, designed once as shared groundwork rather than solved ad
hoc for Weather alone. `022_Google_Calendar` had deliberately scoped
itself to avoid needing this a phase early; `023_Weather` genuinely needed
a real OpenWeatherMap API key, so this is where it landed. The mechanism:
an encrypted `secrets` table (`backend/app/db/models.py`'s `SecretModel`,
the **eighth** real database table, migration
`0008_create_secrets_table.py`) + Fernet symmetric encryption
(`backend/app/core/secrets/fernet_encryptor.py`, the only module
importing `cryptography`) + a single env-only master key
(`SECRET_ENCRYPTION_KEY`, never DB-overridable). `backend/app/services/
secrets_service.py`'s `SecretsService` is the contract every later Phase
5 feature should call directly for its own credential
(`set_secret`/`get_secret`/`delete_secret`/`list_secret_names`) — **no
REST endpoint ever returns a decrypted value**: a generic introspection
router (`GET /api/v1/secrets`, `DELETE /api/v1/secrets/{name}`) covers
names-and-revocation only, and Weather's own
`PUT`/`DELETE /api/v1/weather/api-key` is the actual write path. OS
keyring integration and a full external vault (HashiCorp Vault, etc.)
were both considered and explicitly rejected — see
[docs/architecture/06_SECURITY.md](docs/architecture/06_SECURITY.md)'s
"Secrets management" section for the full reasoning. OpenWeatherMap was
chosen over Open-Meteo (also free, but keyless — rejected specifically
because this feature needed a real credential to exercise the mechanism
above) and WeatherAPI.com (a smaller, less battle-tested free tier) after
checking current terms, not assuming from memory — see `023`'s own
"Provider decision." `weather_location` is a plain, clearable
DB-overridable Setting (reusing `022`'s exact pattern); the API key
itself is deliberately **not** a Setting, underscoring the Settings-vs-
Secrets split every later Phase 5 feature pairing a non-sensitive config
value with a real credential should also follow. A real Dashboard
`WeatherWidget` (current conditions, a short forecast strip) replaces the
last remaining `PlaceholderWidget` tile, which — with no more callers —
was deleted as dead code.

`024_News` is also ✅ Done (see
[docs/features/024_News.md](docs/features/024_News.md)) — the second
Phase 5 feature, and the interesting counterpoint to `023`'s own
precondition check: the brief asked whether this feature needs to reuse
`023_Weather`'s secrets storage, and the answer, stated explicitly rather
than assumed, is **no** — an RSS/Atom feed URL carries no credential of
any kind, so there is nothing for `SecretsService` to store here. RSS was
chosen deliberately over a paid/keyed news API (NewsAPI.org and similar)
specifically to avoid reintroducing the very secrets-management need
`023` had just resolved, for no real benefit over RSS on this feature's
own "headline feed" scope — see `024`'s own "Provider decision."
`news_feed_url` is a plain, clearable DB-overridable Setting (reusing
`022`'s/`023`'s exact pattern), the entire configuration surface for this
feature. `app/core/news/rss_provider.py`'s `RssNewsProvider` fetches the
configured feed (`httpx`) and parses it with `feedparser` (BSD-2-Clause,
the de facto standard RSS/Atom parser in Python — verified license and
maintenance status before committing, same discipline `022`'s
`icalendar`/`python-dateutil` check and `023`'s `cryptography` check
already established). No new database table, no new Alembic migration —
headlines have no persistence, the same "read-only integration" shape
`034_Search`/`022_Google_Calendar` already established for themselves. A
real Dashboard `NewsWidget` (headline list, each linking out to its
source article in a new tab via `rel="noopener noreferrer"`) is a
brand-new tile.

`025_Spotify` is also ✅ Done (see
[docs/features/025_Spotify.md](docs/features/025_Spotify.md)) — the
third Phase 5 feature, and the first to actually *need* `023`'s secrets
storage for what it was originally designed for: OAuth tokens. Playback
control/status against a user's own Spotify account via the OAuth
Authorization Code flow — three real Secrets (`spotify_client_id`,
`spotify_client_secret`, `spotify_refresh_token`), no new Setting at all
(unlike `023`/`024`, every piece of configuration here is either a
Secret or an env-only deployment constant, since there's no
non-sensitive per-household preference to represent). `app/services/
spotify_service.py`'s `SpotifyService` is the one stateful singleton
among this phase's services — it holds a single short-lived, in-memory
OAuth `state` nonce between `GET /api/v1/spotify/authorize` and
`GET /api/v1/spotify/callback`, mirroring `016_Session_Memory`'s own
"in-memory, per-process, single default session" precedent. Two
verified, current Spotify platform facts shaped this feature directly:
playback *control* has always required the connected account to have
Premium, and — as of a February 2026 Spotify policy change — a
Developer Dashboard app's *owner* now also needs Premium, capped at 5
allow-listed accounts in the only mode a self-hosted hobby project can
use ("Development Mode"; "Extended Quota" now requires a registered
business with 250k+ MAU). Checked directly against Spotify's own
developer docs and a contemporaneous news report, not assumed — see
`025`'s own "Provider decision" for the full writeup, including why this
doesn't violate the "no paid services required" constraint (Digital
Chintu itself still charges nothing and works fully unconfigured; the
Premium requirement is Spotify's own platform terms for the user's own
account/app, the same "bring your own credential" shape `023`'s
OpenWeatherMap account and `024`'s RSS feed already established, just
with a stricter upstream requirement). A real Dashboard `SpotifyWidget`
(current track, artist, album art, play/pause/skip controls) is a
brand-new tile, deliberately separate from the pre-existing
`NowPlayingTile` placeholder (reserved for a different, more general
future feature, `028_Media_Controller`).

`026_YouTube` is also ✅ Done (see
[docs/features/026_YouTube.md](docs/features/026_YouTube.md)) — the
fourth Phase 5 feature, and a search/playback surface built on the
official YouTube Data API v3 (search) plus the official YouTube IFrame
Player API (playback, entirely client-side, no credential of any kind).
`youtube_api_key` reuses `023`'s secrets storage exactly as its own
precondition anticipated — the simplest credential shape in this app,
since search needs only a plain API key, no OAuth. Unlike `023`/`024`,
there is no paired Setting at all: a search query is per-request input,
not a stored household preference, so the key is this feature's entire
configuration surface. The real design work was the brief's own
"verify current terms and pick deliberately" instruction: `yt-dlp`
(stream extraction) was considered and rejected after checking current
(2026) reporting — a federal lawsuit invoking the DMCA's
anti-circumvention provision (§ 1201) specifically over `yt-dlp` usage,
plus YouTube's own active technical countermeasures ("SABR" blocking)
against extraction tools — a materially worse legal/maintenance posture
than the official Data API's stable, versioned, quota-documented
surface, which needed no such trade-off at all. A real Dashboard
`YouTubeWidget` (search box, results list, inline embedded playback
replacing the results view on selection) is a brand-new tile,
deliberately separate from `NowPlayingTile`/`028_Media_Controller` —
the same reasoning `025_Spotify` already established for itself.

`027_Photo_Frame` is also ✅ Done (see
[docs/features/027_Photo_Frame.md](docs/features/027_Photo_Frame.md)) —
the fifth Phase 5 feature — `028_Media_Controller` remains open, so
this does not yet close the phase. A slideshow/ambient display mode
sourced from a local directory of image
files — no account, no OAuth, no external API required at all for the
core feature, the strongest "no paid services" posture of any Phase 5
feature since there's no external service involved in the happy path
whatsoever. The brief's own precondition (Phase 5's secrets story, if
pulling from a remote source) doesn't apply: no remote provider ships
in this version. Google Photos was considered and explicitly deferred
after verification, not just left out of scope — Google's own March
2025 Library API restriction now limits third-party apps to only
media items the app itself created, making it functionally unable to
read a user's actual photo library at all, a hard dead end for this
feature's obvious use case rather than a licensing/quota trade-off like
`023`/`025`/`026`'s own provider decisions. `app/domain/photos.py`'s
`PhotoProvider` Protocol stays generic enough for a future real remote
source (e.g. a self-hosted server with an actual readable library API)
without a redesign. `PhotoFrameSlideshow.tsx` is a new shared component
— auto-advancing rotation with a crossfade — used by both the
dashboard's on-page panel and the fullscreen page, replacing both
placeholders' decorative content with a real, working slideshow;
`resolve_path()`'s path-traversal defense (handling both `../`
sequences and the classic `Path.__truediv__` absolute-path-join gotcha)
is verified by a dedicated test. Reuses the already-existing
`photo_frame_enabled` Setting for the on/off toggle rather than
introducing a new one — this feature makes what's underneath that
toggle real.

`028_Media_Controller` is also ✅ Done (see
[docs/features/028_Media_Controller.md](docs/features/028_Media_Controller.md))
— the sixth and final Phase 5 feature. **This closes Phase 5.** A
single now-playing widget/control surface that adapts to whichever
media source is active (Spotify or YouTube), without hardcoding an
assumption that only one provider exists — composes entirely over
`025_Spotify`'s and `026_YouTube`'s own already-existing capabilities,
adding no new playback capability of its own, exactly as the brief's own
precondition required. The "media-source abstraction" deliverable
genuinely splits across two layers rather than being one shared
interface pretending both sources are equivalent: a real backend
`MediaSource` Protocol (`app/domain/media.py`) for backend-authoritative
sources (today: Spotify, via a thin `SpotifyMediaSource` adapter over
`SpotifyService` — not a second Spotify integration), and a
frontend-only `NowPlayingInfo` shape (`frontend-dashboard/src/media/`)
that both Spotify's backend response and YouTube's entirely client-side
state (no backend truth exists for it at all — verified by reading
`026_YouTube`'s own widget, not assumed) normalize into for
`NowPlayingTile`/`MediaPage` to render identically. Whichever source was
*most recently activated* wins when both are active, tracked via a
React ref pattern chosen specifically so a just-started source takes
over immediately rather than one render cycle later. No new Setting,
Secret, database table, or WebSocket event — a pure composition layer,
reusing `025_Spotify`'s existing three Secrets to decide whether it
participates in backend aggregation at all.

## Phase 6 — UI Depth

`029_Notifications`, `030_Dynamic_UI`, `035_File_Manager`, and
`048_Admin_Panel` are done — see
[docs/features/029_Notifications.md](docs/features/029_Notifications.md),
[docs/features/030_Dynamic_UI.md](docs/features/030_Dynamic_UI.md),
[docs/features/035_File_Manager.md](docs/features/035_File_Manager.md),
and
[docs/features/048_Admin_Panel.md](docs/features/048_Admin_Panel.md).
**This closes Phase 6.**
`029` is also where the UI Design System
([docs/architecture/09_UI_DESIGN_SYSTEM.md](docs/architecture/09_UI_DESIGN_SYSTEM.md))
got its first shared-primitive extraction beyond `glass` itself (a
`--shadow-elevated` token + `floating-surface` utility, shared by the
toast stack and the notification bell's dropdown panel); `030` reasoned
through the same question for its own UI (a settings-page list, not a
floating overlay) and decided no new shared token was actually needed —
extract further primitives as later Phase 6 features need them. `035`
is flagged security-sensitive by its own brief — a sandboxed, path-
traversal-safe file browser (`app/core/files/local_directory_provider.py`'s
`LocalDirectoryFileProvider`, extending `027_Photo_Frame`'s own
`resolve_path()` containment pattern with null-byte rejection, explicit
cross-OS absolute-path pre-checks, and backslash normalization), with a
dedicated attack-case test matrix and its own new
[docs/architecture/06_SECURITY.md](docs/architecture/06_SECURITY.md)
section ("Sandboxed file access") documenting the design at the same
tier `023_Weather`'s secrets-management design got. `030`'s
forward-compatible `DASHBOARD_WIDGET_IDS` reconciliation is exactly what
let `035` add a new `"files"` dashboard widget with no migration.
`048_Admin_Panel` is also flagged security-sensitive by its own brief —
the first feature in this app requiring any authentication at all. Per
an explicit scope check with the user before implementation (the brief
itself asked for this), it ships a minimal, single-shared-credential
gate (`app/services/admin_auth_service.py`'s `AdminAuthService`,
mirroring `016_Session_Memory`'s own in-memory session-store shape)
protecting only the new `/api/v1/admin/*` surface, not a repo-wide fix
— real multi-user authentication/authorization remains explicitly
deferred to `037_User_Profiles` (Phase 9, not started). See
`docs/features/048_Admin_Panel.md`'s own "Auth scope decision" and the
matching new "Admin panel authentication" section in
[docs/architecture/06_SECURITY.md](docs/architecture/06_SECURITY.md).
The admin UI itself reuses `010_Plugin_Framework`'s already-public
`GET /api/v1/plugins` for its Plugins section, and has two clearly-
labeled, backend-call-free extension-point placeholders (Users, Logs)
for `037_User_Profiles`/`043_Logging`, both Phase 9 features that
haven't started yet.

## Phase 7 — Clients — ✅ Done

`038_Mobile_API` is done — see
[docs/features/038_Mobile_API.md](docs/features/038_Mobile_API.md).
`038` reviewed the entire REST/WebSocket surface for mobile-specific
needs and extended it: `048_Admin_Panel`'s session auth now also works
over an `Authorization: Bearer` header (not just the cookie), a
push-notification device registry exists
(`POST`/`DELETE /api/v1/notifications/devices`, no actual push delivery
yet — a registry only, mirroring `017_Reminders`'s own
`LoggingNotificationSink` "honest stub" precedent), and `GZipMiddleware`
transparently compresses every response for constrained connections.

`039_Android_App` is also done — see
[docs/features/039_Android_App.md](docs/features/039_Android_App.md).
Resolved `frontend-mobile/`'s long-open native-vs-React-Native question
(deliberately left to this feature by `038`'s own precondition):
**React Native, TypeScript, bare `@react-native-community/cli`** — not
native Kotlin/Jetpack Compose, not Expo — evaluated against
cross-platform-where-relevant (the app's own "Android, iOS later" plan,
which only React Native's single codebase actually serves), no-paid-
services (the bare CLI builds entirely on-machine, unlike Expo's paid-
tiered EAS cloud build path), and offline-first-where-practical (a wash
between the two). `frontend-mobile/` is now a real, buildable app —
Dashboard-equivalent Home screen plus one screen each for Reminders,
Alarms, Todos, Shopping List, Notes, and a read-only Calendar (Phase 4's
full productivity set, per the brief's "at minimum" instruction), 51
tests (Jest + React Native Testing Library), and a real
`./gradlew assembleDebug` verified with JDK 17 (React Native 0.86's
Android Gradle Plugin minimum, up from JDK 11 — installed portably,
user-directory only, specifically to prove the native build actually
works rather than trusting the JS layer alone). This is also where the
backend's `snake_case` JSON vs. a generated/transformed TypeScript
client question (see [DEPENDENCY_GRAPH.md](DEPENDENCY_GRAPH.md)) was
finally revisited with a real answer available — `039`'s own
"Casing/client-generation decision, revisited" section keeps
`snake_case` for now, deliberately not bundling a new codegen pipeline
into the same change that first proves the native build toolchain
works; generating a client into the still-empty `shared/` is real,
now-unblocked follow-up work.

`040_Web_App` is also done — see
[docs/features/040_Web_App.md](docs/features/040_Web_App.md). **This
closes Phase 7.** Resolved its own precondition first: "040_Web_App"
is not a second web client — `frontend-dashboard/` (`005_Frontend_Framework`
+ `007_Dashboard`, and every UI feature since) already *is* Digital
Chintu's one web client; the Foundation vision's own "Multi-client" list
names exactly three clients (Smart Display, Web dashboard, Android), no
fourth. Reframed as the brief itself proposed: harden the existing
dashboard for public/remote access. Three concrete, evidence-backed
gaps closed, each traced to an existing line in
`docs/architecture/06_SECURITY.md` (or, for the WebSocket case, derived
directly from that doc's own CORS reasoning): admin login rate limiting
(`app/core/rate_limit.py`, closing `048_Admin_Panel`'s own "no rate
limiting on login attempts" gap), baseline security response headers on
both the backend (`SecurityHeadersMiddleware`) and the dashboard's own
`nginx.conf`, and a WebSocket handshake origin check
(`app/core/ws_origin.py`) closing a real, previously-unnoticed gap —
`CORSMiddleware` never covered the WS upgrade at all, so
`/ws/conversation`/`/ws/notifications` were reachable from any origin
regardless of `CORS_ORIGINS`. Deliberately did **not** add
`Strict-Transport-Security`, a `Content-Security-Policy`, or
general-purpose rate limiting, and explicitly did not pull
`037_User_Profiles`'s repo-wide authentication forward — see that
feature's own "Non-goals" for the reasoning behind each. Manual QA
against a real Docker build caught and fixed a genuine nginx
`add_header`-inheritance bug that would have silently served zero
security headers on `index.html` and every hashed asset — see that
feature's own "Manual QA" for the before/after.

## Phase 8 — Plugin Ecosystem — ✅ Done

`041_Home_Assistant` — the first real plugin built against Phase 1's
extension point (`plugins/home-assistant/`: entities/states/service
calls via Home Assistant's REST API, config via this app's existing
Settings/Secrets mechanisms, a dashboard widget, optional/disableable).
Building it surfaced and fixed a genuine gap in the plugin loader itself
(multi-file plugins couldn't use relative imports between sibling
modules).

`042_Device_Control` — voice and dashboard control of those same
entities, built entirely on `041`'s plugin (no second protocol/vendor
integration — see that feature's own "Architecture decision"): two new
`015_Intent_Router` handlers ("turn on/off <device>", "turn on/off the
lights") and a "Turn off all lights" dashboard button. Surfaced a second
genuine SDK gap — no way for a plugin to reach the intent router — closed
by a new, generic `Plugin.register_intents()` hook (also reusable by any
future plugin needing Settings/Secrets access outside an HTTP request).

See [docs/features/041_Home_Assistant.md](docs/features/041_Home_Assistant.md),
[docs/features/042_Device_Control.md](docs/features/042_Device_Control.md),
and [docs/architecture/05_PLUGIN_SDK.md](docs/architecture/05_PLUGIN_SDK.md)'s
"Learnings from 041_Home_Assistant"/"Learnings from 042_Device_Control"
for the full writeups of both SDK gaps found and fixed.

## Phase 9 — Operations & Release — 🚧 In progress

`036_Backup_Restore` — ✅ Done. Full-instance export/import: a single
versioned zip archive (manifest + a SQLite online-backup snapshot +
`035_File_Manager`'s file tree), triggered from the admin panel
(`048_Admin_Panel`'s existing auth gate, no separate CLI — see that
feature's own "Scope decision"). Restore validates the entire archive
into a temp directory before touching any live state, so a bad upload
fails cleanly. Surfaced and fixed a real test-isolation gap:
`BackupService` reads `DATABASE_URL` directly (bypassing the `get_db`
override every other test relies on), so `tests/conftest.py`'s
`make_test_client()` now also isolates `app.state.backup_service` by
default — see that feature's own "A critical test-isolation gap found
and fixed" and [docs/architecture/03_DATABASE_DESIGN.md](docs/architecture/03_DATABASE_DESIGN.md)'s
"Testing" section.

`037_User_Profiles` — ✅ Done. Real, DB-backed household user accounts
— **resolves `BACKLOG.md`'s repo-wide authentication/authorization item**
as far as household member accounts go. Extends `048_Admin_Panel`'s
own session mechanism (a new, generic `InMemorySessionStore` extracted
from what `AdminAuthService` already did inline) rather than inventing
a second session design, while deliberately keeping the admin
credential (`ADMIN_PASSWORD`, env-only, shared) and household accounts
(DB-backed, per-user hashed passwords) as two separate credential
models — see that feature's own "Architecture decision" for exactly
why. Adds a dashboard profile switcher and a per-profile settings
overlay (theme/assistant voice/language) layered on top of the existing
household-wide Settings (`008_Settings`), via an optional overlay on
`GET /api/v1/settings` that leaves every unauthenticated response
unchanged. Surfaced a real gap in four existing frontend test files
(`DashboardPage`/`SettingsPage`/`ConversationPage`/`App` — each needed
a `UserAuthProvider` ancestor once the new profile switcher started
rendering on those pages), fixed alongside the feature itself.

`043_Logging` — ✅ Done. Closes `BACKLOG.md`'s "004 Backend Core —
remaining gaps" request-logging-middleware item by extending
`core/logging.py` (present since Project Setup) rather than building a
parallel logging path — see that feature's own "Precondition check". A
new `RequestLoggingMiddleware` (`app/core/request_logging.py`) logs one
structured access-log line per request and threads a request id through
every other log line emitted while handling it, plus an `X-Request-ID`
response header on every endpoint in the app. Rotation policy (5MB ×
4 files, ~20MB total cap) is unchanged in substance but now
`Settings`-configurable rather than hardcoded — appropriate for a
Raspberry Pi's limited SD-card storage by staying bounded regardless of
request volume. The Admin Panel's own pre-existing "Logs"
extension-point placeholder is now a real section: `GET
/api/v1/admin/logs` (recent parsed entries, newest first, optional level
filter) and `PATCH /api/v1/admin/logs/level` (change the running
process's effective log level immediately, deliberately not persisted —
same in-memory/process-lifetime posture as `InMemorySessionStore`/
`RateLimiter`). Surfaced and fixed a real test-isolation gap: the first
version of the isolation fixture reused pytest's own per-test `tmp_path`,
which collided with `tests/integration/test_files_api.py`'s own use of
`tmp_path` as its `FILE_MANAGER_ROOT` — fixed by giving logging its own
private tmp directory, the same "found and fixed, not silently worked
around" discipline `036_Backup_Restore`'s own test-isolation fix
established. Manual QA parsed the developer's own real, already-rotated
multi-file log (including a genuine multi-line traceback), not just
synthetic fixtures.

`044_Monitoring` — ✅ Done. Health checks beyond the basic `GET
/api/v1/health` (database reachability, scheduler liveness, disk free
space — the Pi-relevant one) via a new `GET /api/v1/health/detailed`,
and basic in-memory request/error-rate metrics
(`app/core/metrics.py`'s `MetricsCollector`), both surfaced in a new
Admin Panel "Monitoring" section. Deliberately two endpoints, not one —
`GET /health` stays a cheap, always-`200` liveness signal (still what
Docker's own `HEALTHCHECK` polls), while `/health/detailed` is the
readiness-style counterpart that can genuinely report `503`; see that
feature's own "Architecture decision" for the full liveness-vs-
readiness reasoning. `MetricsCollector` is fed by `043_Logging`'s own
`RequestLoggingMiddleware` via constructor injection rather than a
second, parallel middleware. Surfaced and fixed a real, pre-existing
test-harness gap, not caused by this feature but exposed by it: this
suite's `client` fixture never enters `TestClient` as an ASGI lifespan
context manager, so `scheduler.start()` never actually ran in *any*
test in the whole suite — the new scheduler health check was simply the
first thing to ever assert against it. Manual QA verified the full
contract end to end against real infrastructure (a genuine degraded
disk-space detection on the development machine, and real traffic
correctly accumulating in `/admin/metrics`) via direct API calls to a
throwaway instance, after an unrelated stale process and a browser-pane
connectivity issue both blocked the usual interactive click-through.

`045_Performance`, `046_Offline_Mode`, `047_Update_Manager`,
`049_Documentation`, `050_Release_v1` remain open. This phase is also
where CI/CD should grow into actual CD (image publishing, deployment
automation — see
[docs/architecture/07_DEPLOYMENT.md](docs/architecture/07_DEPLOYMENT.md)'s
"Not yet implemented" section) and where `docs/guides/Release_Process.md`
(currently a stub) needs to be filled in for real — confirmed still open
as of `036_Backup_Restore` (see that feature's own "CI/CD precondition
note"), correctly deferred to `050_Release_v1`.

**`052_Cloud_Voice_Endpoints`** (see
[docs/features/052_Cloud_Voice_Endpoints.md](docs/features/052_Cloud_Voice_Endpoints.md))
— requested directly by the user as an enterprise-architecture-review
exercise, not a pre-numbered brief. **All six phases (`052a` through
`052i`) are done.** Evolved `051_Browser_Wake_Word`'s proof that
client-side wake-word detection works against a cloud-hostable backend
into real abstractions: server-side `SpeechProvider`/`WakeWordProvider`
Protocols (`052a`, whisper.cpp/openWakeWord are swappable, not
hardcoded), a documented capability-negotiation message contract (`052b`)
wired up for real (`052e`/`052f`) into `/ws/conversation`'s existing
connection, a shared WebSocket connection-registry primitive with a
heartbeat sweep extracted from `ConversationRuntime`/
`NotificationBroadcaster`'s previously duplicated code (`052c`), a
per-connection `VoiceSessionManager` for optional authenticated private
(non-broadcast) sessions sitting *alongside* — never replacing — `011`'s
existing global household broadcast (`052d`/`052e`), a frontend
`VoiceEndpoint`/`VoiceSessionClient` pair extracted behind
`051_Browser_Wake_Word`'s existing, behavior-preserved browser
implementation (`052f`), real device capability detection (`052g`), a
documented (not hardware-verified — no Android TV device was available)
Android TV compatibility review (`052h`), and closing documentation
(`052i`). Explicitly scoped to single-instance cloud hosting, not
horizontal/multi-replica scaling (a separate, larger initiative this
epic deliberately does not take on) — see `BACKLOG.md`'s "Optional
follow-up to 052" for what's honestly still open (real per-session
private-audio-delivery routing chief among them: private mode is
negotiated and authenticated for real, but audio still delivers via the
existing global broadcast regardless of negotiated mode).

See [docs/features/036_Backup_Restore.md](docs/features/036_Backup_Restore.md),
[docs/SDS/09_Operations/093_Backup.md](docs/SDS/09_Operations/093_Backup.md),
[docs/features/037_User_Profiles.md](docs/features/037_User_Profiles.md),
[docs/architecture/06_SECURITY.md](docs/architecture/06_SECURITY.md)'s
"Household user authentication" section,
[docs/features/043_Logging.md](docs/features/043_Logging.md),
[docs/SDS/09_Operations/094_Logging.md](docs/SDS/09_Operations/094_Logging.md),
[docs/architecture/04_API_GUIDELINES.md](docs/architecture/04_API_GUIDELINES.md)'s
"Observability" section,
[docs/features/044_Monitoring.md](docs/features/044_Monitoring.md),
[docs/SDS/09_Operations/095_Monitoring.md](docs/SDS/09_Operations/095_Monitoring.md),
and [docs/architecture/07_DEPLOYMENT.md](docs/architecture/07_DEPLOYMENT.md)'s
"Health checks & monitoring" section for the full writeups.

## Explicitly not on this roadmap

Anything not listed in `docs/features/001`–`050` — don't add scope beyond
what's already specified without discussing it first.
