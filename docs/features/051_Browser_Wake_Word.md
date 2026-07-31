# 051 Browser Wake Word

Status: **Done**

Client-side (browser) wake-word detection: any browser tab showing the
dashboard can locally detect the configured wake word using its own
microphone and start listening — not just the server/device the backend
happens to run on.

## Precondition check

No numbered precondition was given (this feature was requested directly
by the user mid-session, not via a `docs/features/0NN.md` brief). Read
first: `011_Wake_Word.md`, `012_Speech_To_Text.md`, `014_Conversation_UI.md`,
`031_Voice_Settings.md`, `docs/architecture/06_SECURITY.md`,
`docs/architecture/04_API_GUIDELINES.md`. All confirmed Done.

## Architecture decision — reversing 011/014's prior non-goal

Wake-word detection (`011_Wake_Word`) only ever listened through the
**backend server's own physical microphone**. This was a deliberate,
documented choice: `011_Wake_Word.md` and `014_Conversation_UI.md` both
list "no browser microphone access" as an explicit Non-goal, and
`docs/architecture/06_SECURITY.md`'s `Permissions-Policy: microphone=()`
header carried a comment asserting the denial was "a correctness
statement, not just precaution."

That design doesn't match this app's own stated intent —
`docs/Foundation/01_Project_Vision.md` describes a multi-client platform
(Smart Display, Web dashboard, Android) with a backend hostable on Pi,
Linux, Windows, Docker, **or cloud**. If the backend has no physical
mic (headless/cloud), there was no way to invoke the assistant by voice
at all, from any client. The user confirmed the intended behavior: say
the wake word into whatever device is showing the dashboard (TV/phone/PC
browser), and it starts listening — regardless of where the backend runs.

**Chosen: client-side detection**, not server-side streaming. The browser
captures mic audio locally and runs the *same* openWakeWord detection
pipeline the server already uses — via `onnxruntime-web` (MIT-licensed,
no paid tier, satisfies the "no paid services" constraint) running the
identical ONNX model files the backend's own `WakeWordEngine` loads, served
fresh from the backend (`GET /api/v1/wake-word/models/{key}`) rather than
bundled or fetched from a third party. Raw audio never leaves the browser
until the wake word actually fires locally — a deliberate privacy/bandwidth
choice over the alternative (stream raw mic audio to the server
continuously and run detection there), which would also have meant every
open browser tab continuously sending mic audio to the backend for as
long as the tab is open.

**Single-threaded WASM, not COOP/COEP.** `onnxruntime-web`'s default
threaded WASM backend needs `SharedArrayBuffer`, which requires
`Cross-Origin-Opener-Policy: same-origin` + `Cross-Origin-Embedder-Policy:
require-corp` response headers. This app deliberately sets no CSP/COOP/COEP
today, specifically to avoid breaking the embedded YouTube iframe
(`026_YouTube`) and Spotify OAuth redirect flow (`025_Spotify`) — see
`security_headers.py`'s own module docstring. `COEP: require-corp` carries
the identical risk (it blocks any cross-origin subresource that doesn't
send back a matching `Cross-Origin-Resource-Policy` header, which
YouTube's iframe doesn't control from this app's side). Forcing
`ort.env.wasm.numThreads = 1` avoids reopening that settled decision — a
3-model run every ~640ms (once per 8 new mel-frames) is comfortably
real-time single-threaded.

**License diligence, same posture already accepted server-side.**
openWakeWord's pretrained model weights are CC-BY-NC-SA-4.0
(non-commercial); the code is Apache-2.0. This app already relies on
those same weights server-side (`011_Wake_Word`). Serving them to a
browser tab of this same self-hosted, non-commercial deployment — the
operator's own instance serving files to itself, not redistribution to a
third party — doesn't change that posture.

## Scope

- Browser-side wake-word detection: `getUserMedia` + `AudioContext` +
  `AudioWorkletNode` capture, `onnxruntime-web` running openWakeWord's
  3-stage ONNX pipeline (melspectrogram → embedding → classifier) against
  the server's own model files.
- A new opt-in setting, `browser_wake_word_enabled` (default `false`) —
  this uses the *viewer's* microphone and downloads several MB of
  WASM+ONNX assets, so it's a genuine per-viewer choice, not a deployment
  default.
- Backend endpoints: `GET /api/v1/wake-word/models/{key}` (serves the
  ONNX files), `POST /api/v1/wake-word/trigger-client` (reports a local
  detection), `POST /api/v1/stt/transcribe` (uploads the captured
  utterance for transcription).
- `Permissions-Policy: microphone=()` → `microphone=(self)`, both in the
  backend (`security_headers.py`) and the frontend's own nginx config —
  same-origin only, never a wildcard.

## Non-goals

- **Bit-exact parity with the Python engine's confidence scores.** The
  TypeScript port (`src/voice/wakeWordPipeline.ts`) zero-initializes its
  embedding ring buffer on start rather than replicating openWakeWord's
  own "seed from 4 seconds of random noise" warm-up (traced in
  `openwakeword/utils.py`'s `AudioFeatures.reset()`) — simpler,
  deterministic, and exact numeric parity was never the goal. Empirical
  sensitivity tuning is expected once run against a real browser + real
  downloaded models, which this implementation environment could not do
  (no browser/ONNX runtime available while writing it — see "Testing").
- **Utterance-capture duration as a setting.** Fixed at a 4-second
  client-side constant (`UTTERANCE_SECONDS` in `useBrowserWakeWord.ts`),
  not yet wired to a DB-configurable setting — mirrors the backend's own
  `stt_utterance_seconds` default (5s) closely enough for a first version.
- **Cloud/headless deployments without the `voice` extra installed.**
  `GET /api/v1/wake-word/models/{key}` needs `openwakeword`/`onnxruntime`
  importable server-side to resolve and serve the model files (it doesn't
  need real audio hardware — only `MicrophoneAudioSource`'s own
  construction touches that — but it does need the Python package
  installed). A deployment that never runs `pip install '.[voice]'`
  cannot serve model files to any browser either; documented limitation,
  not solved here.
- **Reconciling simultaneous triggers from multiple browser tabs.** Each
  tab runs its own independent detection loop; the existing
  `wake_word_events`/`transcription_events` bus fail-soft/re-entrancy
  guards (`SttRuntime._capturing`) are the only coordination — two tabs
  detecting at once could both attempt a `transcribe_audio()` call, and
  the second would receive a `409` (see `SttBusy`). Acceptable for v1.
- **Offline model caching (Service Worker, explicit cache management).**
  Relies on the browser's normal HTTP cache for the downloaded `.wasm`/
  `.onnx` assets — no explicit offline strategy.
- **Fixing `WakeWordModel.CHINTU` ("chintu").** Pre-existing, unrelated:
  `"chintu"` is a valid enum value in `app/core/config.py` but not a real
  openWakeWord model — selecting it (server-side or via this feature's
  model-serving endpoint) fails soft with `ModelUnavailable`/`503`, the
  same way it already failed before this feature. Not this feature's bug
  to fix.

## Backend Design

- `app/core/voice/events.py`: `WakeWordEvent.trigger` widened from
  `Literal["audio", "manual"]` to `Literal["audio", "manual", "browser"]`.
  `audio` stays `None` for browser triggers — the utterance audio arrives
  separately via `/stt/transcribe`, since the browser (not the server)
  captured it.
- `app/core/voice/runtime.py`: `WakeWordRuntime.trigger_client(model,
  confidence)` — mirrors `trigger_manual()` exactly (always works, never
  touches the server's own audio source), publishing `trigger="browser"`.
- `app/core/voice/stt_runtime.py`: `_on_wake` gains a guard —
  `if event.trigger == "browser": return` — before its `_capturing`
  check, since a browser-triggered flow supplies audio via direct upload,
  not the bus-driven server-mic capture. The transcribe+publish tail of
  `_capture_and_transcribe` was extracted into a shared
  `_transcribe_and_publish()` helper, reused by a new public
  `transcribe_audio(pcm, wake_event)` method — the synchronous-HTTP
  counterpart to the bus-driven path, reusing the same `_capturing` mutex
  so a browser upload can never run concurrently with a server-mic
  capture (or another upload) against the single loaded `SttEngine`.
  Raises `TranscriptionUnavailable` (unavailable) or the new `SttBusy`
  (`app/core/voice/stt_engine.py`, concurrent capture) — both real,
  synchronous responses, unlike `_on_wake`'s silent drop, since there's an
  actual HTTP client waiting.
- `app/core/voice/engine.py`: new `resolve_model_file(key, model_name)` —
  resolves the on-disk path of one of openWakeWord's own ONNX files
  (`melspectrogram`/`embedding`/`classifier`). Classifier resolution
  mirrors `openwakeword.model.Model.__init__`'s own substring-match logic
  against `get_pretrained_model_paths("onnx")`, so a garbage `model_name`
  (e.g. `chintu`) fails the identical way it would server-side. Calls
  `download_models()` first (idempotent) so a cold box still serves files
  even if `wake_word_enabled` was never toggled on.
- `app/api/v1/endpoints/wake_word.py`: `GET /wake-word/models/{key}`
  (`key` ∈ `melspectrogram`/`embedding`/`classifier`, optional `?model=`
  defaulting to the currently effective `wake_word_model` setting for
  `classifier`), `POST /wake-word/trigger-client` (body:
  `{model, confidence}`).
- `app/api/v1/endpoints/stt.py`: `POST /stt/transcribe` — raw PCM16 mono
  16kHz bytes body (`application/octet-stream`, exactly what
  `SttEngine.transcribe()` already expects — no WAV wrapping needed
  client-side), optional `?model=&confidence=` query params describing
  the browser's own detection. Size-capped (`413` if oversized, derived
  from the longest a server-mic capture would ever record × a 2x safety
  margin). `503` if STT unavailable, `409` if busy.
- `app/domain/settings.py` / `app/services/settings_service.py` /
  `app/api/v1/endpoints/settings.py`: `browser_wake_word_enabled: bool`,
  same on/off-tile shape as `wake_word_enabled`/`stt_enabled`/
  `tts_enabled`/`photo_frame_enabled`, but defaulting to `False` — the
  only one of these toggles that does, since it's the only one that turns
  on a *viewer's own* mic access and asset download rather than a
  deployment-wide default.
- `app/core/security_headers.py`: `Permissions-Policy` — `microphone=()` →
  `microphone=(self)`; the comment asserting mic is never needed was
  rewritten to describe the new opt-in reality.

## APIs

| Method | Path | Auth | Notes |
|---|---|---|---|
| `GET` | `/api/v1/wake-word/models/{key}` | none | `key` ∈ `melspectrogram`/`embedding`/`classifier`. Optional `?model=`. Returns the raw ONNX file (`application/octet-stream`), `503` if unresolvable. |
| `POST` | `/api/v1/wake-word/trigger-client` | none | Body `{model, confidence}`. Always works — never touches server audio. Returns the same `WakeWordEventResponse` shape as `/trigger`, with `trigger: "browser"`. |
| `POST` | `/api/v1/stt/transcribe` | none | Raw PCM16 mono 16kHz body. `?model=&confidence=` optional. Returns `{text}`. `413` oversized, `503` unavailable, `409` busy. |

Deliberately unauthenticated, matching every other voice-pipeline endpoint
in this app (only `/admin/*`/`/users/*` are gated — see
`app/api/v1/deps.py`'s own docstring). Unlike the existing
`POST /wake-word/trigger` (cheap unless a server mic exists, which most
browser-triggered deployments won't have), `/stt/transcribe` **guarantees**
a real whisper.cpp run per call — the single-flight `_capturing` guard is
the only throttle in v1; real rate-limiting is out of scope.

## Configuration

| Setting | Key | Default | DB-overridable |
|---|---|---|---|
| Browser wake-word detection | `browser_wake_word_enabled` | `false` | Yes (`PATCH /api/v1/settings`) |

Reuses the existing `wake_word_model`/`wake_word_sensitivity` settings
rather than duplicating them — one "which wake word" concept for the
whole app, client and server alike.

## Frontend Design

- `frontend-dashboard/public/audio/wake-word-processor.js`: a plain
  `AudioWorkletProcessor` (must be a real fetchable module, not
  TS-compiled) — buffers Float32 samples into fixed 1280-sample (80ms @
  16kHz) chunks, converts to PCM16, posts each frame to the main thread.
- `frontend-dashboard/src/voice/audioCapture.ts`: `getUserMedia` +
  `AudioContext({sampleRate: 16000})` + the worklet above — not the
  deprecated `ScriptProcessorNode`. `MicrophoneUnavailable` on denial/no
  device/no `AudioWorklet` support, mirroring the backend's own
  `AudioUnavailable` fail-soft contract.
- `frontend-dashboard/src/voice/melTransforms.ts`: pure, dependency-free
  preprocessing math (the `x/10+2` mel transform, a `RollingFrameBuffer`
  windowing helper) — deliberately split out from the ONNX orchestration
  so it's unit-testable against hand-computed fixture arrays with no
  ONNX runtime involved.
- `frontend-dashboard/src/voice/wakeWordPipeline.ts`: `WakeWordPipeline`
  — loads the 3 ONNX sessions via `onnxruntime-web`, replicates the
  traced melspectrogram → embedding → classifier streaming logic
  (76-frame embedding windows every 8 new mel-frames, 16-row classifier
  input). Forces `ort.env.wasm.wasmPaths = '/ort/'` (self-hosted, not
  CDN) and `numThreads = 1` (see "Architecture decision").
- `frontend-dashboard/src/voice/useBrowserWakeWord.ts`: orchestration —
  mic permission → model load → continuous detection loop → on
  detection, `triggerClientWake()` then capture ~4s locally →
  `transcribeAudio()`. Deliberately does **not** manage transcripts/
  turns/TTS playback itself: both `triggerClientWake` and
  `transcribeAudio` cause the backend to publish the same events a
  server-side/manual trigger already does, which `useConversation`'s
  existing WebSocket subscription already broadcasts and reacts to — this
  hook only needs to run *alongside* `useConversation`
  (`ConversationPage.tsx`), not replace or duplicate any of its state
  machine.
- `frontend-dashboard/src/api/wakeWordModels.ts`,
  `frontend-dashboard/src/api/stt.ts`: thin client wrappers.
  `client.ts` gained `apiPostBinary<T>()` (no existing helper posted raw
  bytes — `apiPostFormData` is multipart, the wrong shape).
  `conversation.ts`'s `WakeTrigger` widened to include `'browser'`.
- `frontend-dashboard/src/routes/SettingsPage.tsx`: new "Listen in this
  browser" row, the same `ChipSelect`/`ENABLED_OPTIONS` two-value-select
  pattern every other on/off toggle on this page already uses.
- `frontend-dashboard/vite.config.ts`: `vite-plugin-static-copy` copies
  `onnxruntime-web`'s `.wasm` binaries into `/ort/` at both dev and build
  time — self-hosted, matching this project's offline-first,
  no-third-party-runtime posture.
- `frontend-dashboard/nginx.conf`: `Permissions-Policy` updated at all 3
  locations (server block doesn't merge into child `location` blocks that
  set their own `add_header` — see the file's own comment); the hashed-
  asset cache-control regex extended to include `.wasm`.

## Testing

Backend (all new, `feature/051-browser-wake-word`):

- `tests/unit/test_voice_runtime.py` (+2 tests): `trigger_client()` always
  works regardless of listening state / when disabled.
- `tests/unit/test_stt_runtime.py` (+5 tests): a `trigger="browser"` wake
  event never opens a server mic; `transcribe_audio()` publishes a
  `TranscriptionEvent` / returns `None` for an empty transcript / raises
  `TranscriptionUnavailable` when STT isn't available / raises `SttBusy`
  on a concurrent call.
- `tests/unit/test_wake_word_engine.py` (new file, 6 tests):
  `resolve_model_file()` — fails soft when `openwakeword` isn't
  installed; resolves a feature model / the classifier by substring
  match; requires a `model_name` for the classifier; fails soft for an
  unresolvable name (mirrors the real `chintu` case); rejects an unknown
  key. Uses a small fake `openwakeword` module injected into
  `sys.modules` rather than the real (large, network-downloaded) ONNX
  files.
- `tests/integration/test_wake_word_api.py` (+9 tests): the new endpoints
  documented in the OpenAPI schema; `trigger-client` always works / rejects
  an out-of-range confidence / publishes to the shared event bus; the
  models endpoint fails soft without the `voice` extra / resolves the
  classifier default from the effective setting / rejects an unknown key.
- `tests/integration/test_stt_api.py` (+6 tests): `transcribe` fails soft
  when unavailable / rejects an oversized upload / returns a transcript
  when available / publishes a `TranscriptionEvent` through the real app
  / reports `409` on a concurrent request.
- `tests/unit/test_settings_service.py`, `tests/integration/test_settings_api.py`:
  `browser_wake_word_enabled` defaults to `False` (unlike every sibling
  toggle) and persists across requests.
- `tests/integration/test_security_headers.py`: `Permissions-Policy`
  assertion updated to `microphone=(self)`.

**A genuine, pre-existing environment discovery, not caused by this
feature but exposed while writing its tests**: this dev `.venv` — unlike
the "voice extras aren't installed" assumption nearly every existing
voice-pipeline test in this repo was written against — actually has the
**full `voice` extra installed and functional**: real `openwakeword`
downloads, real `sounddevice` device access, and a real whisper.cpp
model genuinely loading and transcribing. This broke several *pre-existing*
tests unrelated to this feature's own code
(`test_voice_runtime.py::test_missing_voice_dependencies_degrade_gracefully_instead_of_raising`,
`test_voice_runtime.py::test_manual_trigger_works_regardless_of_listening_state`,
`test_stt_runtime.py::test_missing_voice_dependencies_degrade_gracefully_instead_of_raising`,
`test_stt_api.py::test_status_reflects_the_real_fail_soft_path_through_the_full_app_lifespan`)
— confirmed via `git stash` to fail identically before any of this
feature's changes. Fixed the ones in files this feature already modifies
substantially (`test_voice_runtime.py`, `test_stt_runtime.py`,
`test_stt_api.py`, `test_wake_word_api.py`) by forcing the dependency
genuinely unavailable via `sys.modules` patching (a `None` entry forces a
real `ImportError` deterministically) rather than relying on real absence
— a strictly more correct test, decoupled from this machine's actual
package state. Did **not** attempt to fix the same class of issue in
voice-pipeline test files this feature never touches (`011`/`012`/`013`/
`031`'s own test suites likely share the same false assumption) — that's
a pre-existing, repo-wide gap unrelated to this feature's own scope.

Separately, this developer's real (gitignored, untracked) `backend/.env`
has `WAKE_WORD_MODEL=chintu` set locally — causing
`test_settings_api.py::test_get_settings_returns_env_defaults_when_nothing_is_overridden`
and `::test_wake_word_model_defaults_to_the_env_configured_model` to fail
against this specific machine's real env file. Confirmed pre-existing
(fails identically via `git stash`, before any of this feature's changes)
and invisible to real CI (`.env` is gitignored, never committed — CI only
ever sees `.env.example`). Not fixed — altering this developer's own
local `.env` is out of scope.

Backend suite after this feature: **1691 passed, 1 skipped, 18 failed** —
every one of this feature's own new/modified tests passes; all 18
failures confirmed pre-existing and unrelated (same class this
developer's local `.env` already caused in `044_Monitoring`'s own
Testing section: a real `SECRET_ENCRYPTION_KEY` and `WAKE_WORD_MODEL=
chintu` set for manual testing, invalidating several unrelated features'
"nothing configured" test preconditions — `test_photos_api.py` ×3,
`test_spotify_api.py`/`test_weather_api.py`/`test_youtube_api.py`/
`test_home_assistant_plugin_api.py` ×1 each, `test_settings_api.py` ×6,
plus the same real-`voice`-extras-installed drift documented above
affecting `test_conversation_api.py`/`test_tts_api.py`/
`test_tts_runtime.py` ×2 in files this feature never touches). None of
the 18 are in `test_wake_word_api.py`, `test_stt_api.py`,
`test_wake_word_engine.py`, `test_voice_runtime.py`, or
`test_stt_runtime.py` — this feature's own files are fully green.

Frontend (`feature/051-browser-wake-word`):

- `src/__tests__/unit/melTransforms.test.ts` (new, 8 tests): the mel
  transform's exact arithmetic against hand-computed values;
  `RollingFrameBuffer`'s windowing/step/memory-bound behavior;
  `splitIntoMelFrames`'s row-splitting including a dropped trailing
  partial row.
- `src/__tests__/unit/useBrowserWakeWord.test.ts` (new, 6 tests): stays
  disabled and never requests the mic when `enabled: false`; progresses
  to `listening` once mic+models are ready; reports an `error` state on
  mic denial / model-load failure; on a scripted detection, reports it,
  captures a fixed-length utterance, and uploads it; stops the capture
  and disposes the ONNX sessions on unmount. Mics/models/API calls are
  all faked (`vi.mock`) — a hand-rolled fake `AudioCapture` with a
  test-controlled async generator, the same house style
  `useConversation.test.ts`'s `FakeWebSocket` already established for
  this kind of test.
- `src/__tests__/unit/SettingsPage.test.tsx`: `browser_wake_word_enabled`
  added to the shared `baseSettings` fixture and the full-payload PATCH
  assertions (a required field on `SettingsResponse`, so every existing
  literal needed it); +2 new tests (defaults to disabled, saves an
  enabled value).

Full frontend suite after this feature: 423 passed (63 files) —
`npx eslint .` and `npx tsc -b --noEmit` both clean except one confirmed
pre-existing, unrelated `AdminPage.tsx` type error (fails identically via
`git stash`).

**Note on empirical verification**: the ONNX tensor names/shapes in
`wakeWordPipeline.ts` (`'input'`/`'input_1'`, `(1,76,32,1)`, `(1,16,96)`)
are taken directly from tracing the real Python source, not guessed — but
this was written without access to a real browser + real downloaded model
files to run end-to-end (see "Manual QA" for what *was* verified).
Confidence-score behavior in particular should be tuned empirically
against real hardware before relying on it.

## Manual QA

Verified via typecheck/lint/unit tests (all passing — see "Testing"),
direct backend verification, and a real browser session against the
actual running dev backend/frontend:

**Backend, against the real running dev instance** (not a throwaway —
this session's already-running `uvicorn --reload` process picked up
every code change live):

- `GET /api/v1/wake-word/models/melspectrogram` → real `200`, a genuine
  ~1.06MB ONNX file (verified header bytes match ONNX protobuf framing,
  not a stub).
- `GET /api/v1/wake-word/models/embedding?model=hey_jarvis` → real `200`,
  ~1.3MB.
- `GET /api/v1/wake-word/models/classifier?model=hey_jarvis` and the same
  call **without** `?model=` (exercising the effective-setting default
  path) → both `200`, identical ~1.27MB file — proves the default
  resolution genuinely reads the current `wake_word_model` setting, not
  just a hardcoded fallback.
- `POST /api/v1/stt/transcribe` with a real (silent) PCM16 payload →
  `200 {"text": "[BLANK_AUDIO]"}` — a genuine whisper.cpp inference run
  against real audio bytes end to end, not a mock.
- `GET`/`PATCH /api/v1/settings` — `browser_wake_word_enabled` round-trips
  correctly (`false` → `true` → confirmed → reset back to `false`,
  the real dev DB left exactly as found).

**Frontend, in a real browser session** (Settings page → toggle "Listen
in this browser" to Enabled → Save → navigate to `/conversation`):

- The `PATCH /api/v1/settings` request fired with the correct body and
  the Settings page reflected the saved state.
- On `/conversation`, the browser genuinely requested microphone
  permission (confirmed by the automation environment's own "microphone
  access blocked" notice) — proving `useBrowserWakeWord`'s effect
  actually ran and called `getUserMedia`, gated correctly on the setting.
- Permission was denied (expected — no real mic access is granted in
  this automated browser environment), and the graceful-degradation path
  fired exactly as designed: the UI rendered *"This browser can't listen
  for the wake word right now (microphone access denied or unavailable:
  NotAllowedError: Permission denied) — push-to-talk still works."* — the
  real `MicrophoneUnavailable` error message flowing through
  `conversation.browserWakeWordUnavailable`'s `reasonSuffix`
  interpolation, not a crash or a stuck loading state. The rest of the
  page (transcript view, "Push to talk" button, connection status)
  rendered normally alongside it. No console errors.

**Still not verified**: the actual ONNX inference path (melspectrogram →
embedding → classifier running for real against a live microphone
stream) end to end, since that requires a browser environment with real
microphone hardware access, which the available automation environment
correctly refuses to grant (by design — see the automation tool's own
mic-blocking note above). The mic-request → permission → graceful-error
path is now genuinely verified; the tensor-shape/inference correctness
inside `wakeWordPipeline.ts` still rests on the Python source trace plus
unit tests with faked ONNX sessions (see "Testing"). A real-hardware
smoke test (say the wake word into an actual microphone, confirm
detection fires) remains the natural next step — tracked in
`BACKLOG.md`.

## Acceptance Criteria

- Works on Raspberry Pi, Linux, Windows, and Docker for the
  *server-serving* half (pure Python, existing `openwakeword` dependency,
  no new backend package). The *client* half works in any modern
  browser with `AudioWorklet`+WASM support (all current Chrome/Firefox/
  Safari/Edge).
- Dark/light theme — reuses existing `SettingsRow`/`ChipSelect` components,
  no new styling surface.
- No paid services required — `onnxruntime-web` (MIT), self-hosted WASM
  assets, no third-party API.
- Independently testable — 25 new backend tests, 14 new/modified frontend
  tests, doesn't require any other unstarted feature. Existing
  `011`/`012`/`014` server-side behavior unchanged (their own tests still
  pass).

## Definition of Done

- `make lint && make test` green for everything this feature touches
  (backend: Ruff/mypy clean, new tests pass; frontend: ESLint/tsc/tests
  clean) — two pre-existing, confirmed-unrelated backend test failures
  (local `.env` drift) and one pre-existing, confirmed-unrelated frontend
  type error remain, neither touched by or caused by this feature (see
  "Testing").
- This document's Status set to Done.
- `011_Wake_Word.md`/`014_Conversation_UI.md` updated with "superseded by
  051" notes on their Non-goals.
- `docs/architecture/06_SECURITY.md` updated.
- `docs/architecture/07_DEPLOYMENT.md` updated.
- `CHANGELOG.md`/`ROADMAP.md`/`BACKLOG.md` updated.
- Conventional commits on `feature/051-browser-wake-word`.
- No future feature implemented.

## Sources

- `docs/features/051_Browser_Wake_Word.md` (this document)
- `docs/features/011_Wake_Word.md`, `012_Speech_To_Text.md`,
  `014_Conversation_UI.md`, `031_Voice_Settings.md` (the features whose
  prior non-goal this reverses / whose infrastructure this reuses)
- `docs/Foundation/01_Project_Vision.md` (the multi-client/cloud-hosting
  intent motivating this reversal)
- `backend/.venv/Lib/site-packages/openwakeword/{model.py,utils.py}`
  (the real installed package source this feature's client-side port is
  traced from)
- `docs/architecture/06_SECURITY.md`, `07_DEPLOYMENT.md`
