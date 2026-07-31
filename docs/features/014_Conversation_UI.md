# 014 Conversation UI

## Status: Done

The visible front-end for the wake-word -> STT -> TTS pipeline (`011`/`012`/
`013`): a real-time WebSocket (`backend/app/core/voice/conversation.py`,
`GET /api/v1/ws/conversation`) pushes pipeline state to a new `/conversation`
dashboard route (`frontend-dashboard/src/routes/ConversationPage.tsx`) that
shows a live transcript, a listening/thinking/speaking state indicator, and
a push-to-talk control. This is the API guidelines' first real WebSocket
feature (`docs/architecture/04_API_GUIDELINES.md`'s "register alongside REST
routes under `api/v1/`" convention).

## Objective

Give a user something to actually watch and interact with while the voice
pipeline runs, without waiting for `015_Intent_Router` (not started) to
exist first.

## A scoping note, read before the rest of this doc

`015_Intent_Router` — the component that would turn a transcript into a real
assistant reply — hasn't started (see `ROADMAP.md`'s Phase 3). Building a
full "conversation" UI without a real conversational brain behind it would
mean inventing one, which is explicitly out of scope for this feature
("do not implement future features"). Instead, `014` demonstrates the full
pipeline end-to-end by **echoing the transcript back through TTS**: once
speech is transcribed, the same text is spoken back via
`POST /api/v1/tts/speak`. This exercises listening -> thinking -> speaking
exactly the way a real reply would, without pretending to be one — the
transcript is clearly labeled "You said:" and the echo "Assistant said:",
and `useConversation.ts` documents the swap point so `015` only has to
change what text is passed to TTS, nothing about the WS/audio plumbing.

## User Stories

- As a user, I open `/conversation` and see whether the voice pipeline is
  currently listening, thinking, or speaking, both visually and via a
  screen reader (`role="status" aria-live="polite"`).
- As a user without a wake-word-capable microphone attached to the server,
  I press "Push to talk" (the same `POST /api/v1/wake-word/trigger`
  fallback `011` already provides) and see the same live states a real
  wake-word detection would produce.
- As a user, I see my own transcribed speech appear as soon as `012`
  finishes transcribing it, and hear/see it echoed back once `013`
  finishes synthesizing it.
- As a user on a server without the `voice` extras installed, I see a clear
  inline notice instead of a silently-broken page.
- As a developer on any OS/browser, this page uses only standard web APIs
  (`WebSocket`, `fetch`, `HTMLAudioElement`) — no native modules, no
  browser microphone access at all (see Non-goals — superseded by
  `051_Browser_Wake_Word`, an explicit, later, opt-in reversal of this
  specific point).

## Functional Requirements

1. `backend/app/core/voice/conversation.py`'s `ConversationRuntime`
   subscribes to the existing `wake_word_events`/`transcription_events`
   buses (`011`/`012`, unmodified) and fans each event out to every
   connected conversation WebSocket as a small JSON message.
2. `GET /api/v1/ws/conversation` (`backend/app/api/v1/endpoints/
   conversation.py`): on connect, sends one `status` snapshot (the same
   data `wake-word/status`, `stt/status`, `tts/status` already expose);
   thereafter pushes `listening_started` (on any wake, audio or manual) and
   `transcript` (on any completed transcription) messages. No client ->
   server messages are expected — voice-pipeline actions stay on the
   existing REST surface.
3. `frontend-dashboard/src/api/useConversation.ts` owns the client-side
   state machine (`idle -> listening -> thinking -> speaking -> idle`),
   the WebSocket connection (auto-reconnect on close), and the
   transcript-echo-via-TTS behavior described above.
4. `frontend-dashboard/src/routes/ConversationPage.tsx` (nav: "Conversation",
   `/conversation`) composes `VoiceStateIndicator`, `PushToTalkButton`, and
   `ConversationTranscript` (`components/conversation/`).
5. Inline notices when `stt.available`/`tts.available` are `false` in the
   status snapshot, or when a `speak()` call fails at runtime — the
   transcript still works without a spoken echo.

## Non-goals

No real assistant intelligence (`015_Intent_Router`'s job, not started —
see the scoping note above), no browser microphone recording/`getUserMedia`
(the assistant's microphone is the server/device's own audio input, per
`011`'s design — this dashboard is a remote control/monitor for it, not
itself an audio source, on any platform) — **superseded by
`051_Browser_Wake_Word`**, which reverses this exact non-goal: a
`051`-enabled browser tab *does* capture its own mic locally for wake-word
detection (still never streaming raw audio to the server — see `051`'s own
"Architecture decision"), reporting through the same
`GET /api/v1/ws/conversation` this page already listens to, no changes
needed here — no persisted conversation history
(ephemeral, in-memory on the client only — no new DB table; `016_Session_
Memory`, not started, is where real persistence belongs), no changes to
`011`/`012`/`013`'s own modules, no guaranteed audio autoplay (browsers may
block `play()` without a sufficiently recent user gesture — handled by
falling back to a silent transcript rather than a crash or a stuck state,
not by fighting browser autoplay policy).

## Non-functional Requirements

- Cross-platform: works identically on Raspberry Pi, Linux, Windows, and
  Docker, and in any modern browser (Chromium, Firefox, WebKit) on desktop
  or mobile — only standard web APIs are used (`WebSocket`, `fetch`,
  `HTMLAudioElement`, `URL.createObjectURL`).
- No paid services required.
- Independently testable without real audio hardware or the `voice`
  extras: the backend WebSocket is tested with fake buses/connections and
  through a real app lifespan (same fail-soft state `011`-`013` already
  exercise); the frontend is tested with a fake `WebSocket`/`Audio`, and
  the E2E smoke test fully mocks the socket and REST calls.
- Accessible: state changes are screen-reader announceable
  (`role="status" aria-live="polite"`), the transcript is a live region
  (`aria-live="polite"` on the list, so new turns are announced without
  re-reading history), the push-to-talk control is a real `<button>`
  (keyboard-operable, respects `prefers-reduced-motion` globally via the
  existing `MotionConfig`).
- Fails safely: a WebSocket disconnect auto-reconnects (fixed 3s delay);
  an unavailable STT/TTS component degrades to a visible notice, never a
  silent dead end; a blocked `audio.play()` falls back to idle instead of
  hanging on "thinking"; a "listening" turn that never produces a
  transcript (STT unavailable, or genuine silence) times out after 20s
  back to idle with an explanatory message instead of leaving the UI (and
  the push-to-talk button) stuck indefinitely — caught in manual QA
  against a real dev backend with STT unavailable.

## Backend Design

New module in the existing `backend/app/core/voice/` package:

- `conversation.py` — `ConversationRuntime`: holds a set of connections
  (typed via a minimal `ConnectionLike` Protocol, not a concrete
  `starlette.websockets.WebSocket`, so unit tests need no real socket),
  subscribes to `wake_word_events`/`transcription_events` once in
  `start()` (mirrors `WakeWordRuntime`/`SttRuntime`/`TtsRuntime`'s own
  lifecycle, called from `main.py`'s `lifespan()`), and fans out
  `listening_started`/`transcript` messages. A connection's `send_json`
  failing, or a listener raising, only ever drops that one connection —
  same fail-soft isolation the existing event buses already apply to their
  own listeners.

`backend/app/api/v1/endpoints/conversation.py` — the WebSocket route
itself: accepts the connection, registers it with `ConversationRuntime`,
sends the initial `status` snapshot (reading `wake_word_runtime.status`/
`stt_runtime.status`/`tts_runtime.status` — no new status concept), then
blocks on `receive_text()` purely to detect disconnects (Starlette's
mechanism for this), unregistering in a `finally`.

`main.py` wiring: `create_app()` constructs `ConversationRuntime()` (no DB
access, always safe — same reasoning as the other three runtimes).
`lifespan()` starts it right after `tts_runtime`, and stops it **first** on
shutdown — it's a pure consumer of the wake-word/STT buses, so nothing
depends on it, same reasoning `013` documented for stopping TTS before
STT/wake-word.

TTS is **not** called from the backend event handler — `ConversationRuntime`
only ever forwards `transcript` messages; the frontend itself calls
`POST /api/v1/tts/speak` with the transcribed text. This keeps `013`'s
"any future feature calls `synthesize()` directly" design intact rather
than growing a second, event-triggered TTS call path inside the backend.

## Database

None. The transcript is ephemeral client-side state — no new table, no
migration. (Real conversation persistence is `016_Session_Memory`'s job,
not started.)

## APIs

- `GET /api/v1/ws/conversation` (WebSocket, not part of the OpenAPI schema
  — FastAPI doesn't document WebSocket routes there, same as any other
  WS-based API). No new REST endpoints; the frontend calls the existing
  `POST /api/v1/wake-word/trigger` and `POST /api/v1/tts/speak`.

## WebSocket Events

Server -> client only, JSON text frames:

| `type` | Sent when | Shape |
|---|---|---|
| `status` | Once, immediately on connect | `{wake_word: {enabled, listening, model, reason}, stt: {enabled, available, model, reason}, tts: {enabled, available, voice, reason}}` |
| `listening_started` | Any `WakeWordEvent` (audio-driven or manual push-to-talk) | `{trigger: "audio"\|"manual", detected_at}` |
| `transcript` | Any `TranscriptionEvent` | `{text, confidence, transcribed_at, trigger}` |

No client -> server messages are defined.

## Configuration

None new. Reuses the existing `wake_word_enabled`/`stt_enabled`/
`tts_enabled`/`tts_voice` settings (`008`/`011`-`013`) as reported in the
`status` message — no new Settings key for this feature itself.

## Test Plan

- **Backend unit** (`tests/unit/test_conversation_runtime.py`):
  `ConversationRuntime` driven by fresh event buses and a small fake
  connection — message shape/delivery for both event types, no delivery
  before `start()`/after `stop()`, per-connection disconnect, a failing
  connection dropped without affecting others, `start()` idempotency.
- **Backend integration** (`tests/integration/test_conversation_api.py`):
  `TestClient.websocket_connect` through the real app (with and without
  the lifespan having run, same pattern as `011`-`013`'s own integration
  suites) — status snapshot on connect, a real wake-word trigger forwarded
  over the socket, a published `TranscriptionEvent` forwarded, and a stale
  disconnected connection not breaking a later trigger.
- **Frontend unit**: `useConversation.test.ts` (fake `WebSocket`/`Audio` —
  connection lifecycle, all four message/state transitions, the full
  transcript -> thinking -> speaking -> idle turn, the speak-failure
  fallback, `startListening`'s idle-only guard, reconnect-after-close,
  and cleanup-on-unmount), `VoiceStateIndicator.test.tsx`,
  `PushToTalkButton.test.tsx`, `ConversationTranscript.test.tsx`,
  `ConversationPage.test.tsx` (mocks `useConversation` directly to check
  the unavailable-notices wiring). `App.test.tsx` gained a nav-link test;
  `MobileNav.test.tsx`'s existing focus-trap tests were updated for the
  new nav item in the tab order.
- **E2E** (`tests/e2e/conversation.spec.ts`): fully network-mocked
  (`page.routeWebSocket` for the socket, `page.route` for
  `/wake-word/trigger` and `/tts/speak`) — a full push-to-talk turn, and
  the pipeline-unavailable notices. Runs on `chromium` (all suites) plus
  `firefox`/`webkit`/`mobile-chrome` (scoped to this spec only via
  `playwright.config.ts`'s per-project `testMatch`, since — unlike this
  spec — `smoke.spec.ts` drives one real, shared dev backend and stays
  chromium-only/serial to avoid cross-project races on that shared state).

## Manual QA

1. `make backend-dev` + `make frontend-dev` (no `voice` extras installed) —
   open `/conversation`, confirm the STT/TTS-unavailable notices appear and
   the page doesn't error.
2. Click "Push to talk" — confirm the indicator shows "Listening…" then
   settles back to "Ready" (no transcript, since STT is unavailable).
3. With `voice` extras installed and real hardware: press "Push to talk",
   speak, confirm the transcript appears and is spoken back.
4. Disconnect network/stop the backend — confirm the indicator shows a
   disconnected state and automatically reconnects once the backend is
   back.
5. Resize to a mobile viewport — confirm the layout, indicator, and button
   all remain usable and readable in both light and dark mode.

## Acceptance Criteria

- Works on Raspberry Pi, Linux, Windows, and Docker.
- Works in Chromium, Firefox, and WebKit, at both desktop and mobile
  viewports, using only standard web APIs.
- Dark and light themes supported (existing `Card`/`Button`/`Heading`/
  `Text` primitives, no new tokens needed).
- No paid services required.
- Feature is independently testable without real audio hardware, the
  `voice` extras, or `015_Intent_Router` existing.

## Definition of Done

- `backend/app/core/voice/conversation.py`,
  `backend/app/api/v1/endpoints/conversation.py`, registered in
  `router.py`, wired into `main.py`'s `create_app()`/`lifespan()`.
- `frontend-dashboard/src/api/{conversation,useConversation}.ts`,
  `components/conversation/{VoiceStateIndicator,PushToTalkButton,
  ConversationTranscript}.tsx`, `routes/ConversationPage.tsx`, wired into
  `app/router.tsx` and `app/navigation.ts`.
- Backend tests: `tests/unit/test_conversation_runtime.py`,
  `tests/integration/test_conversation_api.py`. 93% backend statement
  coverage maintained; the new modules are at 100%.
- Frontend tests: 5 new unit test files plus updates to `App.test.tsx`/
  `MobileNav.test.tsx` for the new nav item — full suite green (139 tests).
- `tests/e2e/conversation.spec.ts`, `tests/playwright.config.ts` (new
  `firefox`/`webkit`/`mobile-chrome` projects, scoped to this spec),
  `tests/README.md` updated.
- `make lint && make test` green (backend + frontend).
- `firefox` E2E project verified working in principle (webkit/chromium/
  mobile-chrome all pass the same spec) but not run to completion on this
  particular dev machine — a missing Visual C++ redistributable blocks
  launching Playwright's bundled Firefox locally, tracked in
  `BACKLOG.md`, not a code/config gap.

## Sources

- [MDN: WebSocket](https://developer.mozilla.org/en-US/docs/Web/API/WebSocket),
  [MDN: HTMLMediaElement autoplay guide](https://developer.mozilla.org/en-US/docs/Web/Media/Autoplay_guide) —
  standard web APIs this feature relies on, and the autoplay-policy
  reasoning behind the speaking/idle fallback.
- [Playwright: WebSocket mocking (`page.routeWebSocket`)](https://playwright.dev/docs/mock#mock-websockets) —
  the mocking approach used by `tests/e2e/conversation.spec.ts`.

## Git

Branch `feature/014-conversation-ui-Part1` (on top of
`feature/013-text-to-speech`). Conventional commits. CHANGELOG updated.
