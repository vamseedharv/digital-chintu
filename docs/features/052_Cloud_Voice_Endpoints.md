# 052 Cloud Voice Endpoints

Status: **All six phases done (`052a` through `052i`). See each phase's own progress section below for exactly what shipped vs. what's an honestly-flagged remaining gap — most notably, real per-session private-audio delivery (§ Phase 4 progress) and real hardware verification on Android TV (§ Phase 5 progress) are both explicitly out, tracked in `BACKLOG.md`, not silently unimplemented.**

## Phase 6 progress (`052i`)

Closes the epic. Documentation only, no code:

- `docs/architecture/04_API_GUIDELINES.md`'s WebSocket section moved from
  "Planned... nothing below is implemented" to describing the real,
  wired-up `052e`/`052f` negotiation flow, with an explicit "Known
  limitation" callout (mode is negotiated/reported accurately; no
  separate private-audio-delivery channel exists yet).
- `docs/architecture/06_SECURITY.md` documents `052e`'s WS session
  identity addition — scoped narrowly (private-mode negotiation only;
  the broadcast path's lack of authentication is unchanged, per Design
  Decision 1).
- `docs/architecture/07_DEPLOYMENT.md` gained a "Cloud voice provider
  configuration" section pointing at `052a`'s `SpeechProvider`/
  `WakeWordProvider` seam for a future cloud-STT adapter — honestly
  states that only the boundary exists, no second implementation ships.
- `docs/architecture/05_PLUGIN_SDK.md` gained the clarification the
  Phase 1 plan called for: `052a`'s provider Protocols are **not** built
  on the plugin system, and why (different trust model — see that
  section for the full reasoning).
- `ROADMAP.md`, `CHANGELOG.md`, `BACKLOG.md` updated (see those files
  directly).

## Phase 5 progress (`052g` + `052h`)

- **`052g` — real capability detection**
  (`frontend-dashboard/src/voice/capabilities.ts`, new): replaces the Gap
  Analysis's "browser client silently assumes AudioWorklet+WASM support
  with no fallback path" line item. Detects `audioWorklet`,
  `sharedArrayBuffer`, `mediaRecorder`, `opus` (all via straightforward
  runtime feature checks) and `wasmSimd` (via the canonical
  `wasm-feature-detect`-style `WebAssembly.validate()` probe module —
  unverified against a real browser in this environment, same disclosed-
  gap treatment `051_Browser_Wake_Word`'s own ONNX pipeline code already
  got). Feeds `052f`'s `buildCapabilityReportMessage()` — see
  `useConversation.ts`'s `socket.onopen` handler.
- **`052h` — Android TV compatibility review**: no real Android TV
  device or emulator was available in this environment (same constraint
  `051_Browser_Wake_Word`'s own manual QA section already disclosed for
  its ONNX pipeline) — this is a **documented code review against known
  constraints, not a hardware-verified pass**, tracked as an open
  verification gap in `BACKLOG.md`, matching this project's established
  "verification gaps, not skipped" convention (see the Phase 1 plan's
  own Phase 5 validation note anticipating exactly this outcome).
  Findings from reviewing `capabilities.ts`/`browserVoiceEndpoint.ts`
  against publicly documented Android TV WebView behavior:
  - `AudioWorklet` has shipped in Chromium since well before any
    currently-supported Android TV OS version's bundled WebView — likely
    fine on any device receiving WebView updates, but a budget/EOL box
    frozen on an old WebView build could still lack it; `audioCapture.ts`
    already throws `MicrophoneUnavailable` in that case, which
    `useBrowserWakeWord` already surfaces as an `error` state — no new
    handling needed, the existing fallback path covers this.
  - `SharedArrayBuffer` requires `COOP`/`COEP` response headers this app
    deliberately doesn't set (see `security_headers.py`'s own docstring)
    — reads `false` identically on every platform, Android TV included;
    not a platform-specific concern.
  - `getUserMedia` on Android TV depends on the **embedding app**
    granting the WebView the `RECORD_AUDIO` Android permission — a bare
    web-based Android TV browser without that permission will reject
    `getUserMedia` regardless of Chromium's own capability, indistinguishable
    from any other permission-denied case `MicrophoneUnavailable` already
    handles.
  - D-pad/remote-control navigation: the wake-word Settings toggle
    (`051_Browser_Wake_Word`) is a standard focusable form control, which
    Android TV's WebView focus system generally handles via normal tab
    order — no custom focus management was added or found necessary, but
    this specific claim is the most speculative part of this review and
    the first thing to verify once real hardware is available.
  - **Recommendation**: treat this review as directional, not a
    pass/fail gate — re-verify against a real Android TV WebView (or at
    minimum `chrome://inspect`-attached remote debugging) before
    advertising Android TV as a supported client anywhere user-facing.

## Phase 4 progress (`052e` + `052f`)

- **`052e` — WS session identity**: `app/api/v1/deps.py`'s
  `get_current_websocket_user` resolves the `chintu_user_session` cookie
  during the `/ws/conversation` WS handshake (`Depends()` + `Cookie()`
  both work in FastAPI WebSocket routes, same as HTTP) — a genuinely new
  dependency, not a reuse of `get_current_user_optional`, since that one
  takes `Request` and FastAPI's DI doesn't resolve a `Request`-typed
  param inside a WebSocket route (`WebSocket` and `Request` are distinct
  types sharing a common `HTTPConnection` base at the ASGI level, not
  interchangeable for DI purposes). `VoiceSessionManager.negotiate()` now
  takes `authenticated_user_id: int | None` and genuinely grants
  `mode="private"` only when both `wants_private` and a real
  authenticated session are present — no longer the hardcoded "always
  broadcast" `052d` shipped with.
- **`052f` — real wiring, both sides**:
  - Backend: `/ws/conversation` (`app/api/v1/endpoints/conversation.py`)
    now optionally parses one inbound message type — `capability_report`
    — constructs a per-connection `VoiceSessionManager`, and replies with
    `session_config`. A connection that never sends this (every pre-`052f`
    client) gets the exact original behavior, proven by the full
    pre-existing WS test suite passing unmodified plus new tests covering
    the silent-default path explicitly.
  - Frontend: `voiceEndpoint.ts` (the `VoiceEndpoint` interface) +
    `browserVoiceEndpoint.ts` (`BrowserVoiceEndpoint`, a **behavior-
    preserving extraction** of `051_Browser_Wake_Word`'s
    `useBrowserWakeWord` effect body — proven by the complete, unmodified
    pre-existing `useBrowserWakeWord.test.ts` suite passing against the
    refactored code) + `voiceSessionClient.ts` (the `capability_report`/
    `session_config` message types + `buildCapabilityReportMessage()`).
    `useConversation.ts`'s existing `/ws/conversation` connection — not a
    second connection — now sends a capability report on `socket.onopen`
    and stores any `session_config` reply for introspection; every
    existing observable behavior (status/listening_started/transcript
    handling, reconnect logic) is unchanged, proven by the complete,
    unmodified pre-existing `useConversation.test.ts` suite passing.
- **Known, deliberate limitation carried forward from `052d`**: `mode`
  is negotiated and reported accurately (including real `"private"`
  grants now that `052e`'s auth exists), but no separate private-audio-
  delivery channel exists — every session's actual voice traffic still
  flows through the pre-existing global broadcast regardless of
  negotiated mode. The approved Phase 1 plan's own reviewed scope never
  specified new audio-transport message types (only `capability_report`/
  `session_config` were designed in `052b`) — building real per-session
  audio routing is additional, undesigned work, tracked as a follow-up
  in `BACKLOG.md` rather than either silently skipped or rushed into an
  under-designed implementation.

## Phase 3 progress (`052d`)

- **`VoiceSessionManager`** (`backend/app/core/voice/session_manager.py`,
  new) + its domain types (`backend/app/domain/voice_session.py`, new:
  `CapabilityReport`, `SessionConfig`, `AudioFormat`) — the per-connection
  component the Proposed Architecture's component diagram called for,
  built on `052a`'s `SpeechProvider` Protocol and `052b`'s documented
  message contract. `negotiate(report) -> SessionConfig` currently always
  returns `mode="broadcast"` regardless of `wants_private` (honest, not a
  placeholder: `052e`'s authenticated WS session identity hasn't landed,
  so private mode genuinely isn't grantable yet — falls back rather than
  erroring the connection, exactly as `052b`'s spec requires).
  `transcribe(pcm)` delegates straight to the injected `SpeechProvider` via
  `asyncio.to_thread`, the same contract `SttRuntime` already uses — and
  deliberately never touches `wake_word_events`/`transcription_events`
  (Design Decision 3), proven by a test that subscribes to
  `transcription_events` during a `transcribe()` call and asserts nothing
  arrives.
- **Ships inert, exactly as planned**: no endpoint, no `main.py` wiring, no
  route touches this class — it is unreachable by any production client,
  same as the Rollback section's own claim for this phase. Full unit
  coverage instead (`tests/unit/test_voice_session.py`,
  `tests/unit/test_voice_session_manager.py`), the same "prove it in
  isolation before wiring it up" discipline `052a`'s Protocols already
  used.
- Real wiring — a WS endpoint (or query-param opt-in on the existing one)
  that actually constructs a `VoiceSessionManager` per connection — waits
  for `052e` (authenticated session identity, so private mode has
  something real to check) and `052f` (a real client that sends a
  `capability_report`), per the epic's own Migration Strategy sequencing.

## Phase 3 progress (`052c`)

- **Shared `ConnectionRegistry` primitive** (`backend/app/core/ws_registry.py`,
  new): extracted from `ConversationRuntime`
  (`backend/app/core/voice/conversation.py`) and `NotificationBroadcaster`
  (`backend/app/core/notifications/broadcaster.py`), which had each
  independently implemented their own `ConnectionLike` Protocol, `set` of
  connections, and connect/disconnect/broadcast-with-silent-drop loop —
  confirmed structurally identical by this doc's own Phase 1 architecture
  review. Both now delegate to the shared registry; neither module's own
  public surface (`connect`/`disconnect`/`broadcast`, `start`/`stop` for
  `ConversationRuntime`) changed for its callers — a pure internal refactor,
  proven by the full pre-existing unit/integration suites for both passing
  with **zero assertion changes** (only new test cases were appended).
- **Heartbeat sweep added** (neither predecessor had one, per the Risk
  Assessment's own "No heartbeat/timeout exists in current WS routes" row):
  `ConnectionRegistry.start_heartbeat()` proactively broadcasts a
  `{"type": "heartbeat"}` message to every connection on a timer
  (`ws_heartbeat_interval_seconds`, new env-only config knob, default 30s,
  same tier as the reminder/alarm check intervals), dropping any connection
  whose send fails — the same silent-drop contract `broadcast()` already
  used. Bounds how long a silently-dead connection can linger in the
  registry to the heartbeat interval, instead of "until the next real
  broadcast happens to be attempted" (previously unbounded for a quiet
  channel). Confirmed safe to send with zero frontend changes: both
  `useConversation.ts` and `NotificationCenterProvider.tsx` already ignore
  unrecognized `type` values in their message handlers. Documented
  limitation (see `ws_registry.py`'s own module docstring): this is
  send-and-catch-failure, not real bidirectional ping/pong with a
  client-side response deadline — a `send_json()` call can still block
  rather than raise immediately depending on OS-level socket buffering, so
  it's a real improvement over today's behavior, not complete liveness
  detection. Real ping/pong is out of `052c`'s scope (would require client
  participation) — deferred, not decided against.
- **`NotificationBroadcaster` gained a `start()`/`stop()` lifecycle**
  (previously had none, per its own docstring's explicit claim) — solely to
  own the registry's heartbeat task, wired into `main.py`'s `lifespan()`
  the same way `ConversationRuntime`'s already was (started after
  `conversation_runtime`, stopped alongside it in shutdown order).
- Test coverage: new `tests/unit/test_ws_registry.py` (broadcast fan-out,
  drop-on-fail, heartbeat delivery, idempotent start, disabled-via-`None`)
  plus new heartbeat-wiring tests appended to
  `test_conversation_runtime.py`/`test_notification_broadcaster.py`.

This directly satisfies Design Decision 5 (WS registry extraction ordered
before `VoiceSessionManager`, not as a follow-up cleanup) — `052d` can now
build on this shared primitive from the start instead of adding a third
independent connection-management implementation.

## Phase 2 progress (`052a` + `052b`)

- **`052a` — `SpeechProvider`/`WakeWordProvider` Protocols**: shipped as
  designed, zero behavior change. `SpeechProvider` (`backend/app/core/voice/stt_engine.py`)
  and `WakeWordProvider` (`backend/app/core/voice/engine.py`) are narrow
  `Protocol`s matching `SttEngine.transcribe(pcm) -> str` and
  `WakeWordEngine.detect(frame) -> list[Detection]` exactly. `SttRuntime`/
  `WakeWordRuntime`'s injectable `engine` parameter (and `WakeWordRuntime`'s
  `_listen_loop`) are now typed against the Protocols, not the concrete
  classes — `SttEngine`/`WakeWordEngine` satisfy them structurally (Python
  `Protocol`s are duck-typed, no explicit inheritance needed) and remain
  the only real implementations. Proven by two new tests
  (`test_a_bare_speech_provider_conformance_object_...`,
  `test_a_bare_wake_word_provider_conformance_object_...`) that inject a
  fake implementing *only* the Protocol's one method — no subclassing, no
  extra surface — through the existing constructor seam, plus the full
  pre-existing `011`/`012` test suites passing completely unmodified
  (proving the "zero behavior change" claim, not just asserting it).
- **`052b` — capability-negotiation message contract**: documented in
  `docs/architecture/04_API_GUIDELINES.md`'s new "Planned: bidirectional
  capability negotiation" section — a versioned (`v: 1`) JSON envelope,
  `capability_report` (client → server) and `session_config` (server →
  client) message shapes, spec-only. No runtime component consumes it yet
  — that's `052c`/`052d`.

Deliberately *not* done in this phase (as planned): no `VoiceSessionManager`,
no shared WS registry extraction, no client-side changes. `SttEngine`/
`WakeWordEngine` remain whisper.cpp/openWakeWord-specific — only the
*boundary* exists now, not a second real provider implementation (out of
this epic's own scope, per its Non-goals).

An enterprise-architecture-review-style planning document, requested directly by the user (not from a pre-numbered brief), evolving the voice pipeline from "the backend owns a physical microphone" to "any client (desktop browser, mobile browser, Android TV browser/WebView, future native apps) owns its own microphone; the backend is cloud-hostable and deployment-agnostic." Explicitly Phase 1 only per the request — **no code was written for this feature**. This document is the full research + review + plan deliverable, reviewed and approved before any implementation begins.

**Naming note**: the requesting prompt suggested epic `051`. That number was already taken — `051_Browser_Wake_Word` (client-side wake-word detection, browser mic → local ONNX inference → backend) shipped in the same session, immediately before this request. This epic is `052`, understood explicitly as the *next* increment on top of `051`, not a replacement for it. `051` already proved the hardest technical question (does client-side wake-word detection against server-served models work end-to-end, in a real browser, against a real cloud-hostable backend) — it does, verified against a real running instance. This epic is about generalizing that proof into real abstractions rather than accumulating more one-off trigger paths.

## Precondition check

Read first, directly (not just doc summaries — actual source): `docs/architecture/06_SECURITY.md` and the real code it describes (`security_headers.py`, `ws_origin.py`, `rate_limit.py`, `sessions.py`); `docs/architecture/07_DEPLOYMENT.md` and `docker-compose.yml`; `docs/features/038_Mobile_API.md`/`039_Android_App.md`/`040_Web_App.md` and `frontend-mobile/`'s real API client layer; `docs/architecture/05_PLUGIN_SDK.md` and `backend/app/core/plugins.py`; `backend/app/core/notifications/broadcaster.py` vs. `backend/app/core/voice/conversation.py`; `ROADMAP.md`/`BACKLOG.md`/`DEPENDENCY_GRAPH.md`; and the full `051_Browser_Wake_Word` implementation (already known in depth, having just been built). Two parallel research passes plus one independent pressure-test pass (adversarially checking the proposed design, not just validating it) were run before writing the plan below — findings from the pressure-test pass are folded into "Design Decisions" (§9) as corrections to the original proposal, not presented as if they were right the first time.

## 1. Executive Summary

**Current architecture**: one physical microphone, owned by whichever machine runs the backend process, feeding a server-side wake-word → STT → conversation pipeline that broadcasts to every connected dashboard viewer. `051_Browser_Wake_Word` added a second, independent trigger path (browser-local detection + upload) that feeds the *same* global broadcast, proving client-side capture works end-to-end against a real cloud-hostable backend, but without introducing any of the abstractions (a client interface, a session concept, a provider boundary) that would let this generalize past "browser" to "any client."

**Limitations this exposes**:
- No concept of "a client" or "a device" exists anywhere in the backend's data model — only "a user" (household account) and, unrelatedly, "an admin session." A `push_devices` table exists but is an unauthenticated, unused token registry with no owning-user link.
- The conversation WebSocket (`/ws/conversation`) is global-broadcast-only, receive-only from the client's perspective, and **has no authentication at all** — any connection that passes the CORS-style Origin check receives the full household voice transcript stream.
- STT (`SttEngine`) and wake-word (`WakeWordEngine`) are concrete classes, not interfaces — there is no way to point a cloud deployment at Azure/Deepgram/OpenAI STT instead of local whisper.cpp, which matters because whisper.cpp inference has a real CPU/RAM cost a minimal cloud instance may not want to pay.
- No device/browser capability negotiation exists — the browser client silently assumes `AudioWorklet` + WASM support with no fallback path, which is a real risk on Android TV browsers specifically.
- Two independent, byte-for-byte-duplicated WebSocket connection-registry implementations already exist (`ConversationRuntime`, `NotificationBroadcaster`) — a preview of the duplication a third (`VoiceSessionManager`) would add if built the same way a third time.

**Why this evolution is required**: the product vision (cloud-hosted, any browser, any device, future native apps) is fundamentally incompatible with "the backend owns a microphone." `051` proved the browser half of the fix works. This epic is about generalizing that proof into a real abstraction (`VoiceEndpoint` client-side, `SpeechProvider`/`WakeWordProvider` server-side, a real per-connection session concept) rather than accumulating more one-off trigger paths.

## 2. Architecture Review

**Strengths** (worth explicitly preserving, not just noting):
- The existing event-bus handoff (`wake_word_events` → `transcription_events` → `ConversationRuntime` broadcast) is a genuinely clean fan-out design for its actual use case: one household, one shared conversation, multiple passive viewers (a kitchen display, a phone glancing at the transcript). `011`'s own module has an explicit stability contract other features already depend on ("this interface is treated as stable, per `012`'s precondition") — this epic must not violate that.
- `051`'s provider-agnostic model-serving pattern (`GET /api/v1/wake-word/models/{key}` resolves and streams whatever the server's own `openwakeword` install has, rather than bundling weights) is a reusable template for "serve capability X to a client without baking deployment specifics into the frontend."
- Session-cookie auth (`InMemorySessionStore[T]`, shared by `AdminAuthService` and `UserAuthService` since its `037`/`038` extraction) is a clean, small, well-tested primitive — the right thing to build a per-connection identity concept on top of, not replace.
- `038_Mobile_API`'s bearer-token-as-alternate-transport pattern (same session, two transports) is exactly the right shape for "a non-cookie-jar client authenticates the same way a browser does" — directly reusable for any future native `VoiceEndpoint`.

**Weaknesses**:
- **No shared WebSocket infrastructure.** `ConversationRuntime` and `NotificationBroadcaster` each define their own `ConnectionLike` Protocol, their own `set[ConnectionLike]`, their own connect/disconnect/broadcast-with-silent-drop loop — confirmed structurally identical, and `broadcaster.py`'s own docstring admits the duplication outright. Neither has a heartbeat/timeout mechanism for detecting a dead connection that never sends a clean close.
- **No WebSocket authentication.** `is_allowed_ws_origin` checks *origin*, not *identity* — confirmed zero cookie/bearer check on `/ws/conversation` today. This is a pre-existing gap, not something `051` introduced, but it blocks "private per-session conversations" outright until fixed.
- **No provider abstraction anywhere in the voice pipeline.** `SttEngine`/`WakeWordEngine` are concrete, whisper.cpp/openWakeWord-specific classes with no `Protocol` boundary — confirmed by direct reads of both.
- **The Plugin SDK is not reusable here.** `Plugin` ABC is filesystem-discovered, in-process, "equivalent trust to core code, not a security boundary" — the opposite trust model from "a remote client selects its own capture implementation." This needed stating explicitly because a provider pattern superficially resembles the plugin system; they are not the same problem.
- **No device/capability data model.** Confirmed nowhere in the schema — not in Settings (two layers only: household, per-user), not in `push_devices` (bare token registry, no user FK, no capability field, unused).

**Coupling**: low-to-moderate. The voice pipeline's internal coupling (engine → runtime → event bus → conversation runtime → WS broadcast) is intentionally loose (event-bus mediated), which is exactly why `051` could add a second trigger path without touching `011`'s code. The frontend is more tightly assumption-coupled: `useBrowserWakeWord` and `useConversation` are two independent hooks that only agree with each other *by virtue of both reacting to the same backend broadcast* — there is no client-side session state machine that owns both.

**Scalability / cloud readiness**: single-instance only, by design, today. Docker Compose, no Kubernetes manifests anywhere in the repo. SQLite, two in-memory session stores, one in-memory rate limiter, one in-memory metrics collector, two in-memory WS connection registries, and in-process APScheduler jobs all assume exactly one backend process. **This is fine for "cloud-hostable" (a single ECS task / Cloud Run instance / VM works today) but is a hard blocker for "horizontally scalable."** This epic scopes itself to the former and treats the latter as explicitly out of scope (see §4, §8).

## 3. Gap Analysis

| Dimension | Current Architecture | Target Architecture |
|---|---|---|
| Microphone ownership | Backend (server-mic path, `011`) *or* the specific browser tab that captured it (`051`), as two unrelated code paths | Explicit `VoiceEndpoint` abstraction on any client; backend never assumes a mic |
| Wake-word execution | Server (`WakeWordEngine`, openWakeWord) or browser (`onnxruntime-web`, same models) — two concrete implementations, no shared interface | `WakeWordProvider` concept covering both, understood as two genuinely different lifecycles (long-running listen loop vs. per-utterance) rather than one forced interface |
| Speech-to-text | Hardcoded local whisper.cpp (`SttEngine`) | `SpeechProvider` Protocol; whisper.cpp is the default implementation, cloud providers (Azure/Deepgram/OpenAI/Google) become swappable without touching call sites |
| Conversation transport | One global, unauthenticated, receive-only `/ws/conversation`, broadcast to every connection | Existing global broadcast preserved unmodified (Pi/smart-display path) *plus* an additive, authenticated, per-connection private mode for client-capture sessions |
| Client abstraction | None — `useBrowserWakeWord` is a concrete browser implementation with no interface boundary | `VoiceEndpoint` (capture/detection orchestration, swappable per platform) + thin `VoiceSessionClient` (protocol framing, shared by every `VoiceEndpoint`) |
| Capability negotiation | None — browser client assumes `AudioWorklet`+WASM unconditionally | An explicit negotiation message exchanged at session start; graceful degradation to push-to-talk-only when unsupported |
| Device/client identity | None — only "user" (household account) and "admin" exist as identities; `push_devices` is an unauthenticated, unused token registry | A real per-connection identity, threaded from the existing `UserAuthService` cookie session (not a new auth system) |
| WS connection management | Duplicated independently in `ConversationRuntime` and `NotificationBroadcaster`, no heartbeat/timeout | Shared connection-registry primitive, reused by both existing broadcasters *and* the new per-session manager |
| Cloud hosting | Already true for the *voice-input* path specifically, as of `051` (no mic dependency to serve model files / accept uploads) | Unchanged claim, generalized to more client types — **not** a claim about horizontal scaling, which stays explicitly out of scope |

## 4. Impact Analysis

| Module | Impact | Notes |
|---|---|---|
| Frontend — Voice | High | `useBrowserWakeWord`/`audioCapture.ts`/`wakeWordPipeline.ts` refactored *behind* a new `VoiceEndpoint` interface — behavior-preserving extraction, not a rewrite. New `VoiceSessionClient` (protocol framing) is net-new. |
| Frontend — Conversation | Medium | `useConversation.ts` gains awareness of private-session mode (opt-in); existing global-broadcast behavior is the unconditional default and must not regress. |
| Frontend — Settings | Low | Possibly one new setting (default session privacy mode) — no change to the two-layer (household/user) settings model itself; explicitly **not** introducing per-device settings in Phase 1. |
| Frontend — Android/iOS native | None in Phase 1 | `frontend-mobile/` does zero audio work today and stays that way — a native `VoiceEndpoint` implementation requires native audio modules, explicitly out of this epic's early scope. |
| Backend — Voice core (`011`/`012`/`013`) | None (by design) | `runtime.py`/`engine.py`/`audio.py`/`stt_engine.py`'s *behavior* is unchanged; `SttEngine`/`WakeWordEngine` gain a `Protocol` wrapper around their existing public methods, a non-behavioral refactor. |
| Backend — Conversation (`014`) | Medium, additive-only | `ConversationRuntime` untouched. New `VoiceSessionManager` is a parallel, opt-in component for private sessions — does not read from or write to the existing global buses. |
| Backend — WebSocket infra | Medium | New shared connection-registry primitive extracted from `ConversationRuntime`/`NotificationBroadcaster` (both refactored to use it, behavior-preserving) — prerequisite for `VoiceSessionManager`, not a byproduct. |
| Backend — Auth/Security | Medium-High | `/ws/conversation`'s current zero-authentication state must be explicitly decided on (fixed for private mode only, or left as-is for the household-broadcast default — see §9 Decision 1). New capability-negotiation message shape. Session identity threaded into the WS handshake for private mode only. |
| Backend — Settings/DB | Low | Likely one new setting; **no new device/capability table in Phase 1** — capability negotiation is per-connection, in-memory, ephemeral (matching `016_Session_Memory`'s already-established "deliberately not persisted" precedent), not DB-backed. |
| Deployment | Low in Phase 1 | No Kubernetes work, no horizontal-scaling work. Docker Compose/single-instance story is unchanged in scope. |
| Testing | Medium-High | New unit coverage for the WS registry extraction, `VoiceSessionManager`, `SpeechProvider`/`WakeWordProvider` Protocol conformance; new frontend coverage for `VoiceEndpoint`/`VoiceSessionClient` abstractions (largely re-homed from `051`'s existing `useBrowserWakeWord` tests). |
| Documentation | Medium | New sub-feature docs, updates to `06_SECURITY.md` (WS auth), `07_DEPLOYMENT.md` (provider config), `05_PLUGIN_SDK.md` (explicit note that the provider pattern here is *not* the plugin system). |

## 5. Proposed Architecture

### 5.1 Component diagram (target state)

```
┌─────────────────────────────── CLIENT (any) ───────────────────────────────┐
│                                                                              │
│   ┌─────────────────┐        ┌──────────────────────┐                     │
│   │  VoiceEndpoint   │───────▶│  VoiceSessionClient   │                     │
│   │ (per-platform:   │        │ (shared protocol      │                     │
│   │  Browser/WebView/│        │  framing — capability  │                    │
│   │  future Native)  │        │  negotiation, audio     │                   │
│   └─────────────────┘        │  chunk send, state recv)│                    │
│                                └──────────┬─────────────┘                   │
└───────────────────────────────────────────┼─────────────────────────────────┘
                                             │  WebSocket (bidirectional)
                                             ▼
┌─────────────────────────────── BACKEND (cloud-hostable) ───────────────────┐
│                                                                              │
│   ┌───────────────────────┐         ┌────────────────────────────┐        │
│   │  WS Connection         │◀───────▶│  VoiceSessionManager        │        │
│   │  Registry (shared,     │         │  (per-connection; opt-in    │        │
│   │  extracted from        │         │  private mode; owns         │        │
│   │  existing broadcasters)│         │  capability negotiation)    │        │
│   └───────────┬────────────┘         └───────────┬────────────────┘        │
│               │                                    │                        │
│   ┌───────────▼────────────┐          ┌───────────▼────────────┐          │
│   │  ConversationRuntime    │          │  SpeechProvider          │          │
│   │  (UNCHANGED — global    │          │  (Protocol; whisper.cpp  │          │
│   │  household broadcast,   │          │  default, cloud STT      │          │
│   │  server-mic path, 011)  │          │  pluggable)              │          │
│   └───────────┬────────────┘          └─────────────────────────┘          │
│               │                                                             │
│   ┌───────────▼────────────┐          ┌─────────────────────────┐          │
│   │  wake_word_events /     │          │  WakeWordProvider        │          │
│   │  transcription_events   │          │  (server-side lifecycle  │          │
│   │  (UNCHANGED, global)    │          │  only — client-side      │          │
│   └────────────────────────┘          │  detection stays in       │          │
│                                         │  VoiceEndpoint, per §9.3)│         │
│                                         └─────────────────────────┘          │
└──────────────────────────────────────────────────────────────────────────────┘
```

The critical property of this diagram: **the left column (existing, `011`-rooted) and right column (new, this epic) are physically separate data paths that never cross.** `ConversationRuntime` keeps consuming the global buses exactly as it does today. `VoiceSessionManager` never touches those buses — its data comes directly from its own WS connection and goes directly back out the same connection.

### 5.2 Voice Endpoint lifecycle (client-side state machine)

```
   initialize()
        │
        ▼
  ┌───────────┐   requestPermission() denied   ┌────────────┐
  │   Idle    │────────────────────────────────▶│ Unavailable │──▶ push-to-talk fallback
  └─────┬─────┘                                  └────────────┘
        │ requestPermission() granted
        ▼
  ┌───────────────┐   capability negotiation    ┌──────────────────┐
  │ Initializing   │────────────────────────────▶│ WakeListening     │
  │ (load models)  │                              └─────────┬─────────┘
  └───────────────┘                                          │ wake detected
                                                               ▼
                                                    ┌──────────────────┐
                                                    │ SpeechStreaming   │
                                                    └─────────┬─────────┘
                                                               │ utterance complete
                                                               ▼
                                                    ┌──────────────────┐
                                                    │ Processing        │ (server: STT → LLM → TTS)
                                                    └─────────┬─────────┘
                                                               │
                                                               ▼
                                                    ┌──────────────────┐
                                                    │ Playback           │
                                                    └─────────┬─────────┘
                                                               │
                                                               └──▶ back to WakeListening
                                                    dispose() ──▶ Idle (from any state)
```

### 5.3 Session negotiation sequence

```
Client                          Backend
  │  connect (WS upgrade)          │
  │────────────────────────────────▶│  origin check (existing) +
  │                                  │  identity check (new, private-mode only)
  │  ◀─── session_accepted ─────────│
  │  {supported_providers,           │
  │   default_mode}                  │
  │                                  │
  │──── capability_report ─────────▶│  {audio_worklet, wasm_simd,
  │                                  │   shared_array_buffer, opus,
  │                                  │   media_recorder, wants_private}
  │                                  │
  │  ◀─── session_config ───────────│  {mode: broadcast|private,
  │                                  │   stt_provider, audio_format}
  │                                  │
  │  (client now runs its own       │
  │   VoiceEndpoint state machine    │
  │   per §5.2, using the agreed     │
  │   config)                        │
```

## 6. Feature Breakdown

Dependency-ordered. Each is independently shippable and testable, matching this repo's existing convention (one feature branch, one doc, `make lint && make test` green, before the next starts). None started yet — this section is the plan, not a status report.

1. **`052a` — `SpeechProvider` / `WakeWordProvider` server-side Protocols.** Pure refactor: wrap the existing `SttEngine`/`WakeWordEngine` concrete classes behind narrow `Protocol` interfaces with identical method signatures. Zero behavior change. De-risks everything after it. *Lowest risk, natural starting point.*
2. **`052b` — Capability-negotiation message contract.** Define the actual data shape (client → server capability report, server → client session config) as a versioned message schema, without yet building the manager that consumes it. Written and reviewed before `052c` so that component isn't redesigned mid-flight.
3. **`052c` — Shared WebSocket connection-registry extraction.** Extract the duplicated `ConversationRuntime`/`NotificationBroadcaster` connection-management code into one reusable primitive; refactor both existing broadcasters onto it (behavior-preserving); add the heartbeat/timeout mechanism neither currently has. *Prerequisite for `052d`, not a follow-on.*
4. **`052d` — `VoiceSessionManager` backend component.** New, per-connection, opt-in. Built on `052c`'s registry and `052b`'s negotiation contract. Consumes `052a`'s `SpeechProvider`. Never touches `wake_word_events`/`transcription_events`. Ships behind an explicit opt-in so the default household-broadcast path is provably unaffected.
5. **`052e` — WS session identity (private mode only).** Threads the existing `UserAuthService` cookie session into the WS handshake, scoped strictly to connections requesting private mode.
6. **`052f` — Frontend `VoiceEndpoint` + `VoiceSessionClient` extraction.** Refactors `051`'s existing `useBrowserWakeWord`/`audioCapture.ts`/`wakeWordPipeline.ts` behind the new interfaces — a restructuring of proven code, not a rewrite.
7. **`052g` — Device capability detection + graceful degradation.** `AudioWorklet`/WASM/SIMD/`SharedArrayBuffer`/`MediaRecorder`/Opus feature detection at `VoiceEndpoint.initialize()`, feeding the `052b` capability report. Falls back to push-to-talk-only when detection fails.
8. **`052h` — Android TV browser/WebView compatibility pass.** Primarily verification + capability-fallback tuning against `052f`/`052g` (a WebView still exposes `getUserMedia` if the hosting app grants permission — expected to be mostly a reuse of `BrowserVoiceEndpoint`, not a new implementation) plus focus/remote-input handling research for the settings toggle UI.
9. **`052i` — Documentation + `06_SECURITY.md`/`07_DEPLOYMENT.md` updates, provider configuration guide.** Closes the epic.

**Explicitly deferred to a later, separate epic (not `052`)**: horizontal scaling / multi-replica backend support (session stores, scheduler, DB), native Android/iOS `VoiceEndpoint` implementations, cloud STT provider *implementations themselves* (only the Protocol boundary ships here — Azure/Deepgram/etc. adapters are follow-on work once the boundary exists and a real deployment needs one).

## 7. Migration Strategy

- **The Raspberry Pi / server-mic deployment path is never modified.** `011_Wake_Word`'s `WakeWordRuntime`, `engine.py`, `audio.py` are untouched throughout this epic — nothing in the proposed design calls into those modules except through the two already-existing, already-stable entry points `trigger_manual()`/`trigger_client()`.
- **`ConversationRuntime`'s global broadcast is the unconditional default**, preserved byte-for-byte in behavior. Every new capability (private sessions, provider negotiation) is strictly additive and opt-in.
- **Incremental, feature-flagged rollout**: `052d`'s `VoiceSessionManager` should ship inert (reachable but never activated) until `052e`/`052f`/`052g` land.
- **No database migration required for Phase 1** — capability negotiation is per-connection and ephemeral, matching `016_Session_Memory`'s established "deliberately not persisted" precedent.
- **No breaking API changes** — every new endpoint/message type is additive; no existing endpoint's request/response shape changes.

## 8. Risk Assessment

| Risk | Category | Mitigation |
|---|---|---|
| `/ws/conversation` has no authentication today; adding private sessions without deciding this explicitly could ship a false sense of privacy | Security | Explicit decision required before `052e` ships (§9 Decision 1) — documented either way, not silently assumed |
| Android TV browsers/WebViews may lack `AudioWorklet`/WASM SIMD/`SharedArrayBuffer` support desktop Chrome has | Browser compatibility | `052g`'s capability negotiation + graceful degradation to push-to-talk; test against at least one real Android TV WebView before `052h` is called done |
| Building `VoiceSessionManager`'s connection handling a third time (after `ConversationRuntime`/`NotificationBroadcaster`) entrenches duplication | Technical debt | `052c` ordered explicitly before `052d`, not as a follow-up |
| Scope creep: "add private sessions" quietly expanding into anonymous sessions, session-list UI, per-session persistence | Delivery risk | `052e` explicitly capped: authenticated user only, single active session per connection, no persistence beyond WS lifetime |
| No heartbeat/timeout exists in current WS routes — `VoiceSessionManager` state could leak on abnormal disconnects | Reliability | Heartbeat/timeout added as part of `052c`'s shared registry, not deferred |
| whisper.cpp inference cost may be unacceptable on a minimal cloud instance with no local GPU/CPU budget | Performance | `052a`'s `SpeechProvider` boundary is the mitigation itself — a cloud STT adapter becomes possible without further architecture work |
| A future cloud-STT-provider choice could introduce new licensing constraints (ToS restricting redistribution/self-hosting) | Licensing | Flag at `052i` — apply the same "surface licensing surprises before coding" discipline already established for Piper/openWakeWord |
| Testing complexity: per-connection state + capability negotiation + provider swapping multiplies test matrix size | Testing | Provider `Protocol`s enable fake/mock providers in tests, following the exact pattern `051`'s own tests already established |
| Horizontal-scaling blockers (in-memory session stores, scheduler, SQLite) could be mistaken for in-scope | Scope risk | Explicitly out of scope (§2, §4, §6) — single-instance cloud deployment is the claim, not multi-replica horizontal scaling |

## 9. Design Decisions

Resolved via an independent pressure-test pass before being written here — not open questions.

1. **Broadcast stays the default; private sessions are additive and capped.** `ConversationRuntime`'s global household broadcast remains unconditional default behavior. Private, per-session conversations are opt-in, require an authenticated `UserAuthService` session threaded into the WS handshake (not a new auth system), and are scoped in Phase 1 to "single active session per connection, no persistence beyond WS lifetime."
2. **`VoiceEndpoint` is frontend-only, and it's actually two interfaces.** The backend never implements it. `VoiceEndpoint` (capture/wake-detection, swappable per platform) sits on top of a thinner, shared `VoiceSessionClient` (protocol framing) so future platforms don't reimplement wire-protocol handling, only capture.
3. **`VoiceSessionManager` and `ConversationRuntime` solve different problems and must stay physically separate.** `ConversationRuntime` remains the correct model for "one physical mic, one household, multiple passive viewers" and is never modified. `VoiceSessionManager` never reads from or writes to `wake_word_events`/`transcription_events` — forcing session-scoping onto an inherently global bus was identified as unnecessary complexity to avoid.
4. **`SpeechProvider` is a server-side Protocol, independent of where audio capture happens.** `SttEngine.transcribe(pcm: bytes) -> str` is already a clean, narrow boundary. `WakeWordProvider` is deliberately not forced into one interface spanning client and server — they have genuinely different lifecycles.
5. **Sequencing correction applied**: WS registry extraction (`052c`) moved before `VoiceSessionManager` (`052d`) as a prerequisite. Capability-negotiation contract (`052b`) is its own step, defined before the manager that consumes it is built.
6. **Device identity: deferred, not decided.** `push_devices`' lack of a user FK is a real gap for a future "list my devices" feature, but this epic doesn't require solving it — private sessions get identity from the existing user cookie session.

## 10. Implementation Plan (phased, none started)

**Phase 1 — this document.** Objectives: architecture review, gap analysis, migration strategy. Complete. Validation: user review and explicit sign-off before any code (satisfied — see approval note below). Rollback: N/A, no code changes made.

**Phase 2 — `052a` + `052b`.** Zero-behavior-change Protocol refactor of `SttEngine`/`WakeWordEngine`; define the capability-negotiation schema. Validation: `make lint && make test` green, existing `011`/`012` test suites unmodified and still passing. Rollback: trivial git revert, no data/state implications.

**Phase 3 — `052c` + `052d` (inert).** Extract shared WS registry with heartbeat/timeout; stand up `VoiceSessionManager` reachable but not yet activated. Validation: full existing WS test suites green with zero assertion changes. Rollback: registry extraction is refactor-only; the manager is net-new and unreachable by production clients.

**Phase 4 — `052e` + `052f`.** Real auth into private-mode handshake; refactor `051`'s browser implementation behind the new client-side interfaces. Validation: `051`'s existing manual-QA scenarios re-verified against the refactor; new private-session flow verified end-to-end against a real running backend. Rollback: behavior-preserving frontend refactor, safe to revert independently.

**Phase 5 — `052g` + `052h`.** Real feature detection wired into negotiation; verified Android TV compatibility. Validation: manual QA on real hardware/emulator (may land as a BACKLOG verification gap if hardware isn't available, matching this project's existing convention). Rollback: additive degradation logic, safe to revert.

**Phase 6 — `052i`.** Documentation close-out. Validation: docs review.

## Final Recommendation

**Proceed, with the design decisions in §9 treated as settled inputs to Phase 2, not open questions to re-litigate mid-implementation.** `051_Browser_Wake_Word` already de-risked the hardest technical question — client-side wake-word detection against server-served models works end-to-end, verified against a real running instance. What remains is disciplined abstraction-building on top of a proof that already works, not new R&D. `052a` (wrapping existing STT/wake-word classes in Protocols) is near-zero-risk and the natural next unit of work. Later phases (`052d` onward) should each get their own brief precondition-check-and-confirm step before starting, matching this project's established per-feature convention, since `052b`'s capability-negotiation specifics may reveal adjustments once written out in full.

**Explicitly not yet done as of this document**: no code for any `052a`-`052i` sub-feature has been written. This document was reviewed and approved as the Phase 1 deliverable; a separate, explicit decision is expected before Phase 2 implementation begins.

## Sources

- `docs/features/052_Cloud_Voice_Endpoints.md` (this document)
- `docs/features/051_Browser_Wake_Word.md` (the directly preceding, closely related shipped feature this epic builds on)
- `docs/architecture/06_SECURITY.md`, `07_DEPLOYMENT.md`, `05_PLUGIN_SDK.md`
- `docs/features/038_Mobile_API.md`, `039_Android_App.md`, `040_Web_App.md`
- Direct reads of `backend/app/core/security_headers.py`, `ws_origin.py`, `rate_limit.py`, `sessions.py`, `plugins.py`, `notifications/broadcaster.py`, `voice/conversation.py`, `voice/stt_engine.py`, `voice/engine.py`
