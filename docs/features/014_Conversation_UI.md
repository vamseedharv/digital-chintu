# 014 Conversation UI

## Status: Done

The visible front-end for the `011`/`012`/`013` voice pipeline: a React
conversation surface (`/conversation`) showing live transcript and
listening/thinking/speaking state, wired to the backend over this app's
**first WebSocket connection** (`GET /api/v1/conversation/ws`). Also the
first feature to bring a real, functioning turn end-to-end — say the wake
word (or press a button), get transcribed, hear it echoed back.

## Objective

Give a human something to see and hear from the voice pipeline `011`-`013`
built, and establish this codebase's first real-time push convention
(`docs/architecture/04_API_GUIDELINES.md`'s WebSocket section was
aspirational until this feature).

## The response gap, and how it's handled

There's no intent router (`015`) yet, so nothing generates a real spoken
*response* to what the user says. Confirmed with the project owner before
writing code: the UI **echoes the transcribed text straight back through
TTS** — `012`'s output piped directly into `013`'s input, zero new
intelligence, clearly labeled in the UI copy itself ("Chintu echoes back
what it heard — real responses are a future feature"). This is a
deliberate placeholder, not an attempt to simulate real conversation.

## Addendum: browser-mic capture

The original push-to-talk button reused `011`'s `POST /wake-word/trigger`,
which starts the **backend server's own** `sounddevice` microphone. That
only works when the browser tab and the backend are the same machine — a
phone or another laptop opening the dashboard would make the *server's*
mic listen, not the device the person is actually holding, and never
triggered a browser mic-permission prompt at all. Confirmed with the
project owner: for `/conversation` to genuinely work "on any platform"
(the multi-client vision in `docs/Foundation/01_Project_Vision.md`), the
browser itself needs to capture and upload the audio.

- `POST /api/v1/conversation/listen` — a new endpoint accepting raw
  16-bit mono PCM at `SAMPLE_RATE_HZ` (no WAV header, no multipart). It
  publishes a `WakeWordEvent(trigger="browser")` (the `WakeWordEvent`
  Literal widened from `["audio","manual"]` to add `"browser"` — the one
  necessary touch to `011`'s otherwise-untouched bus contract) so
  `ConversationHub` reacts exactly as it already did for any other
  trigger, then calls a new `SttRuntime.transcribe_uploaded()` — the same
  transcribe-and-publish logic `012`'s own wake-triggered capture uses,
  entered directly instead of via a fresh `MicrophoneAudioSource` capture.
  `SttRuntime._on_wake` skips its own capture for `"browser"` triggers, so
  the server's local mic is never opened for a remote client's turn.
- `frontend-dashboard/src/api/micCapture.ts` — `isMicCaptureSupported()`
  and `MicRecorder` (wraps `getUserMedia` + `MediaRecorder`, resamples to
  mono 16kHz PCM16 via the browser's own `OfflineAudioContext`, not a
  hand-rolled resampler). `VoiceControlButton` becomes a start/stop toggle
  when supported; otherwise it falls back to the original server-mic
  trigger, with a caption explaining why.
- **Known limitation, not a bug**: `getUserMedia` requires a secure
  context (HTTPS, or `localhost`/`127.0.0.1`). A phone opening
  `http://<lan-ip>:5173` — the common self-hosted/Raspberry-Pi LAN setup
  with no TLS — will not get a mic prompt; the UI correctly falls back to
  the server-mic path instead. Adding TLS to a deployment is out of scope
  here; see `docs/architecture/07_DEPLOYMENT.md`.

## User Stories

- As a user, I open `/conversation`, say the wake word (or press "Press to
  talk"), and see the pipeline's state change live — listening, thinking,
  then my words appear as text, then I hear them spoken back.
- As a screen-reader user, every state change and the transcript itself
  are announced automatically (`role="status"`/`role="alert"`), not just
  shown visually.
- As an operator without the `voice` extras installed, the page still
  loads and connects — the WebSocket carries real, live "unavailable"
  errors instead of just hanging on "thinking" forever.
- As the author of a future feature that needs to call TTS, `013`'s
  `POST /api/v1/tts/speak` already exists and works standalone — nothing
  in this feature couples it exclusively to the conversation flow.

## Functional Requirements

1. `backend/app/core/voice/conversation_hub.py`'s `ConversationHub`
   subscribes to `011`'s `wake_word_events` and `012`'s
   `transcription_events` — **no changes to either bus's code**, proving
   those interfaces hold up as real extension points across three
   consuming features now (`012`, `013`, and this one).
2. On a `WakeWordEvent`: broadcast `state:listening`, then `state:thinking`
   once `Settings.stt_utterance_seconds` (the real configured STT capture
   window, not a guess) elapses. If no transcript arrives within a grace
   period, broadcast `state:idle` plus an `error` message (STT-unavailable
   case) — the pipeline must never leave a connected client stuck on
   "thinking" forever.
3. On a `TranscriptionEvent`: cancel any pending timeout, broadcast the
   `transcript`, then `state:speaking` + a `speak` instruction carrying the
   same text (the echo), then `state:idle`.
4. `GET /api/v1/conversation/ws` — the WebSocket route, read-only
   server-push, no client-to-server protocol (see Backend Design).
   `GET /api/v1/conversation/status` — REST introspection (current state,
   connected client count), the same role every other voice-pipeline
   feature's status endpoint plays.
5. Frontend: `/conversation` (`ConversationPage.tsx`), a normal
   sidebar-navigable route (not a full-screen onboarding-style flow, since
   this is revisited repeatedly, not a one-time wizard) showing connection/
   pipeline state, a rolling session-only transcript, and a push-to-talk
   button that calls `011`'s existing `POST /api/v1/wake-word/trigger`
   REST endpoint — no redundant WS control channel.
6. Every pipeline state change and error is exposed via `role="status"`/
   `role="alert"` (implicit `aria-live`), so screen readers announce them
   automatically — not just a visual indicator.

## Non-goals

No real intent/response generation (`015`) — echo only, clearly labeled.
No conversation history persistence — session-only, cleared on reload, no
new DB table. No new DB-backed settings for this feature itself — nothing
new to configure; the hub passively reflects whatever `wake_word_enabled`/
`stt_enabled`/`tts_enabled` already are (if wake-word is off, no
`WakeWordEvent` ever arrives, so the hub just stays idle). No audio
streamed over the WebSocket — `speak` is an instruction, actual audio
bytes come from `013`'s existing REST endpoint. No WebSocket
auto-reconnect — a dropped connection shows "Disconnected" and asks for a
page reload; automatic reconnection is a natural, deliberately deferred
follow-up.

## Non-functional Requirements

- Cross-platform: works on Raspberry Pi, Linux, Windows, and Docker,
  with or without the `voice` extras installed (degrades to a live
  "unavailable" error over the same WebSocket rather than hanging).
- Dark/light themed — every new component (`ConversationStatus`,
  `ConversationTranscript`, `VoiceControlButton`) is built entirely from
  the existing themed primitives (`Card`, `Text`, `Heading`, `Button`,
  `EmptyState`); no new one-off styling.
- Accessible: state changes and errors are screen-reader announceable
  (`role="status"`/`role="alert"`), not just visually indicated — a
  concrete instance of this repo's recurring accessibility constraint,
  not a generic checkbox.
- No paid services required — same as the rest of the voice pipeline.
- Independently testable without real audio hardware, a microphone, or the
  optional ML dependencies (see Test Plan).

## Backend Design

New `backend/app/core/voice/conversation_hub.py`:

- `ConversationState` (`idle`/`listening`/`thinking`/`speaking`).
- `MessageSink` — a minimal `Protocol` (`send_json`) that FastAPI's
  `WebSocket` satisfies structurally, letting unit tests use a tiny fake
  instead of a real socket connection.
- `ConversationHub`: `start()`/`stop()` subscribe/unsubscribe from the two
  existing event buses; `register()`/`unregister()` track connections in a
  `set`; the `_on_wake`/`_on_transcription` handlers implement the state
  machine described in Functional Requirements above, broadcasting to
  every registered connection. No DB-dependent state at all — constructed
  in `create_app()` unconditionally, `start()`/`stop()` called in
  `lifespan()` alongside `WakeWordRuntime`/`SttRuntime`/`TtsRuntime`.

New `backend/app/api/v1/endpoints/conversation.py`: `@router.websocket
("/conversation/ws")` accepts the connection, registers it with the hub,
loops on `receive_text()` purely to detect `WebSocketDisconnect`,
unregisters in `finally`. `GET /conversation/status` reads `hub.state`/
`hub.connection_count` directly.

`main.py`: `ConversationHub` stops **first**, before `stt`/`tts`/
`wake_word`, since it depends on their buses staying alive during its own
shutdown, not the other way around.

### A real bug this feature's testing caught

An early version of the frontend `useConversation` hook set `WebSocket`
event-handler state directly (`socket.onclose = () => setConnectionState
('closed')`, etc.) with no guard against a *stale* connection's callbacks
firing after the effect had already been cleaned up. React's StrictMode
(dev mode only) double-invokes effects — mount, cleanup, mount again — and
the first `WebSocket`'s `close` event, triggered by that cleanup, arrives
*asynchronously*, sometimes after the second, correctly-open connection
had already set state to `'open'`. The Playwright smoke test caught this
reliably (the app appeared permanently "Disconnected"); a manual
browser check earlier in development had gotten lucky with timing and
hadn't. Fixed with the same `let active = true` / `active = false` guard
`useHealth.ts`/`useSettings.ts` already use for their own fetch effects —
now applied consistently to a WebSocket effect too.

## Database

None.

## APIs

- `GET /api/v1/conversation/ws` — WebSocket, JSON text frames:
  `{"type": "state", "state": "idle"|"listening"|"thinking"|"speaking"}`,
  `{"type": "transcript", "text": str, "trigger": "audio"|"manual"}`,
  `{"type": "speak", "text": str}`, `{"type": "error", "message": str}`.
  No client-to-server messages.
- `GET /api/v1/conversation/status` → `{state, connections}`.
- `POST /api/v1/conversation/listen` — browser-mic upload (see Addendum
  above). Body: raw 16-bit mono PCM at `SAMPLE_RATE_HZ`. 400 on an empty
  body, 413 over the 30s safety cap, otherwise always 200 →
  `{accepted: bool, reason: str | null}`.

## WebSocket Events

Covered above — this feature *is* the WebSocket events deliverable. See
`docs/architecture/04_API_GUIDELINES.md`'s now-real WebSocket section for
the conventions established here, to reuse for the next WS feature.

## Configuration

None new. `thinking_after_seconds` (the hub's listening→thinking timing)
reads the existing `Settings.stt_utterance_seconds` (`012`) directly — no
duplicate setting.

## Frontend Design

- `frontend-dashboard/src/api/conversation.ts` — WS URL derivation
  (`API_BASE_URL`'s `http`→`ws`/`https`→`wss`), the message-type
  interfaces mirroring the backend protocol, a defensive
  `parseConversationMessage()` (malformed frames are dropped, never
  crash the UI), `fetchConversationStatus()`, `triggerListening()` (wraps
  `011`'s REST trigger), `speakText()` (wraps `013`'s REST speak endpoint,
  returns a `Blob`). `apiPost()` added to `api/client.ts` alongside the
  existing `apiGet`/`apiPatch`, needed for the first time here.
- `frontend-dashboard/src/api/useConversation.ts` — the hook, following
  `useSettings.ts`'s established two-state-machine shape: `ConnectionState`
  for the socket itself, plus `pipelineState`/`transcript`/`errorMessage`/
  `isSpeaking` driven by incoming messages. On `speak`, fetches the audio
  Blob and plays it via a plain `Audio` element; `isSpeaking` tracks local
  playback, not anything server-broadcast.
- `frontend-dashboard/src/components/conversation/`: `ConversationStatus`
  (the accessible state indicator), `ConversationTranscript` (rolling,
  capped, session-only history), `VoiceControlButton` (push-to-talk,
  built on the existing `Button` primitive).
- `frontend-dashboard/src/routes/ConversationPage.tsx` — registered as a
  normal child route of `AppShell` (`/conversation`), with a matching
  `app/navigation.ts` entry between Home and Settings.

## Test Plan

- **Backend unit** (`tests/unit/test_conversation_hub.py`, 11 tests):
  `ConversationHub` driven by publishing real events onto real
  `WakeWordEventBus`/`TranscriptionEventBus` instances and a small fake
  `MessageSink` — exact broadcast sequence for a full turn, the
  timeout-to-error path, a pending timeout being cancelled by a timely
  transcript, multiple connections receiving identical broadcasts, one
  broken connection not blocking others, `stop()` safely unsubscribing.
  100% coverage on this module.
- **Backend integration** (`tests/integration/test_conversation_api.py`,
  5 tests): Starlette's real `TestClient.websocket_connect()` — status
  endpoint, initial-state-on-connect, connection-count reflection, a real
  end-to-end turn (publishing onto the app's actual event bus singletons
  and reading the exact message sequence off a real test socket), OpenAPI
  coverage for the REST endpoint.
- **Frontend unit**: `useConversation.test.ts` (13 tests, a scriptable
  fake `WebSocket`/`Audio` — connection states, all message types, the
  20-entry transcript cap, malformed-message resilience, the speak→fetch→
  play flow, cleanup-on-unmount) plus component tests for
  `ConversationStatus`/`ConversationTranscript`/`VoiceControlButton`/
  `ConversationPage` (17 tests total across those four).
- **Playwright** (`tests/e2e/conversation.spec.ts`, 2 tests): uses
  `page.routeWebSocket()` to fully replace the real WebSocket connection
  and script a complete mocked turn (state → transcript → speak → idle),
  with `page.route()` intercepting `POST /api/v1/tts/speak` so a real,
  valid WAV response is served without needing `piper-tts` installed in
  the test environment. This is the literal "mocked conversation turn"
  deliverable — no real ML dependency or audio hardware involved. A
  second test covers the error path.
- **Playwright — browser mic capture** (`tests/e2e/conversation-mic-capture.spec.ts`,
  1 test, its own file since Chromium's fake-device launch flags can only
  be set via `test.use()` at file top-level): launches with
  `--use-fake-device-for-media-stream --use-fake-ui-for-media-stream`, so
  real (non-mocked) `getUserMedia`/`MediaRecorder`/`AudioContext` code
  runs against a synthetic audio device with auto-granted permission —
  only the WS connection and `POST /conversation/listen` are mocked.
  Backend additions: `tests/unit/test_stt_runtime.py` (browser-trigger
  skips local capture, `transcribe_uploaded` success/unavailable/empty/
  crashing-engine paths), one `test_conversation_hub.py` passthrough
  test, and `test_conversation_api.py` (400/413 validation, the real
  fail-soft path). Frontend additions: `useConversation.test.ts` (a
  second describe block with hand-rolled `MediaRecorder`/`AudioContext`/
  `OfflineAudioContext` fakes, matching this file's existing
  `FakeWebSocket`/`FakeAudio` convention), `VoiceControlButton.test.tsx`,
  `ConversationPage.test.tsx`, `ConversationTranscript.test.tsx` updated
  for the toggle/caption/`"browser"` trigger label.

## Manual QA

1. `make backend-dev` + `make frontend-dev` (no `voice` extras installed),
   open `/conversation` — confirm it connects (no "Disconnected" state).
2. `curl -X POST http://localhost:8000/api/v1/wake-word/trigger` — watch
   the page live: Listening → Thinking → (after the grace period) Idle
   with a visible "speech-to-text may be unavailable" message.
3. With `voice` extras installed and a real mic: press "Press to talk" (or
   say the wake word), speak, and confirm the transcript appears and is
   echoed back audibly.
4. Toggle dark/light theme — confirm the conversation page follows.
5. Use a screen reader (or the browser's accessibility inspector) to
   confirm state changes and errors are announced, not just shown.
6. Open `/conversation` at `http://localhost:5173` — press the button,
   confirm the browser's own mic-permission prompt appears (not silence),
   speak, press again, confirm the transcript reflects what was actually
   said. Then open the dashboard from a second device on the same LAN
   over plain HTTP — confirm it falls back to the server-mic path with
   the explanatory caption shown, instead of silently failing.

## Acceptance Criteria

- Works on Raspberry Pi, Linux, Windows, and Docker.
- Dark and light themes supported.
- No paid services required.
- Feature is independently testable — including a fully mocked
  conversation turn requiring no real backend voice pipeline.

## Definition of Done

- `backend/app/core/voice/conversation_hub.py`.
- `backend/app/api/v1/endpoints/conversation.py`, registered in
  `router.py`.
- `main.py`: `ConversationHub` constructed in `create_app()`, started/
  stopped in `lifespan()`.
- `frontend-dashboard/src/api/conversation.ts`, `useConversation.ts`;
  `apiPost()` added to `client.ts`.
- `frontend-dashboard/src/components/conversation/*`,
  `routes/ConversationPage.tsx`, route + nav registration.
- Browser-mic capture addendum: `app/core/voice/events.py`'s widened
  trigger Literal, `SttRuntime.transcribe_uploaded`,
  `POST /api/v1/conversation/listen`, `frontend-dashboard/src/api/micCapture.ts`,
  `tests/e2e/conversation-mic-capture.spec.ts`.
- Backend tests: `tests/unit/test_conversation_hub.py`,
  `tests/integration/test_conversation_api.py`. Frontend tests:
  `useConversation.test.ts`, `ConversationStatus.test.tsx`,
  `ConversationTranscript.test.tsx`, `VoiceControlButton.test.tsx`,
  `ConversationPage.test.tsx`; `MobileNav.test.tsx` updated for the new
  nav item's tab order. `tests/e2e/conversation.spec.ts`.
- `docs/architecture/04_API_GUIDELINES.md`'s WebSocket section written for
  real.
- `make lint && make test` green (backend + frontend); Playwright suite
  green (`npx playwright test`, not part of default CI per
  `tests/README.md`, same as the existing smoke suite).

## Git

Branch `feature/014-conversation-ui` (on top of
`feature/013-text-to-speech`). Conventional commits. CHANGELOG updated.
