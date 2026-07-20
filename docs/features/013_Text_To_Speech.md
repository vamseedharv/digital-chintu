# 013 Text To Speech

## Status: Done

On-device text-to-speech via [Piper](https://github.com/OHF-Voice/piper1-gpl)
is implemented as an **opt-in** capability (`backend/app/core/voice/tts_*.py`),
architecturally the odd one out among the three voice-pipeline features so
far: `011`/`012` are event-driven (subscribe to a bus, react to a wake), but
TTS is **request-driven** — a plain `synthesize(text) -> bytes` call any
backend code can make, exposed over HTTP as `POST /api/v1/tts/speak`.

## Objective

Give the assistant (or any future feature) a way to turn text into spoken
audio, entirely on-device, without requiring a paid cloud TTS service.

## A licensing note, read before installing the `voice` extra

Piper's actively-maintained package (`piper-tts`, from
[OHF-Voice/piper1-gpl](https://github.com/OHF-Voice/piper1-gpl)) is
**GPL-3.0-or-later**. The original `rhasspy/piper` was MIT-licensed but is
archived and unmaintained as of October 2025 — pinning it would mean no
further bug fixes, security patches, or new voices. This is a different
situation from `011`'s OpenWakeWord (where only the *model weights* carry a
restrictive CC-BY-NC-SA-4.0 license, not the code itself): here the library
code is GPL.

This was flagged to the user before writing any code (not decided
unilaterally). The chosen mitigation, same as every other ML dependency in
this pipeline: **`piper-tts` is listed only in the opt-in `voice` extras
group** (`backend/pyproject.toml`), never a base dependency, never
bundled/vendored/distributed by this repository — an operator's own `pip
install '.[voice]'` is what pulls in the GPL code, the standard, low-risk
pattern for optional runtime dependencies. Piper's *voice models* are
mostly MIT (the `piper-voices` dataset shell) with some individual voices
under other licenses (e.g. CC BY 4.0, or research-only for a few
Blizzard-derived voices) — check a voice's own `MODEL_CARD` before using it
outside personal/self-hosted use.

## User Stories

- As any backend feature (once one exists — `015`+), I call
  `app.state.tts_runtime.synthesize(text)` and get WAV audio bytes back,
  without needing to know anything about Piper.
- As an operator who's installed the `voice` extra, `POST /api/v1/tts/speak`
  with `{"text": "..."}` returns playable audio.
- As an operator on constrained hardware or without the extra installed,
  the backend still boots normally; `GET /api/v1/tts/status` explains why,
  and `/speak` returns a clear `503` rather than hanging or crashing.
- As an operator, I can change which Piper voice speaks via
  `PATCH /api/v1/settings {"tts_voice": "..."}` — a genuine per-deployment
  preference, not just a deployment-time env var (unlike `011`/`012`'s
  model choices).

## Functional Requirements

1. `backend/app/core/voice/tts_engine.py`'s `TtsEngine` wraps a single
   Piper voice, lazily importing `piper` so importing the module never
   fails without it installed.
2. **Offline-first voice provisioning**: on construction, if the voice's
   `.onnx` file isn't already present under `TTS_MODELS_DIR`, it's fetched
   once via `python -m piper.download_voices <voice> --data-dir <dir>`
   (subprocess, since no documented Python-callable download function
   exists). Every subsequent startup finds the cached file and skips the
   network call entirely — "offline-first where practical" applied the
   same way `011`/`012` already do for their models.
3. `backend/app/core/voice/tts_runtime.py`'s `TtsRuntime` constructs the
   engine for the *effective* (possibly DB-overridden) voice at startup,
   degrading to a `reason`-carrying status if unavailable — never raising.
   No event bus, no background task: `synthesize()` is a plain, blocking
   method any caller can invoke directly (via `asyncio.to_thread` from
   async code, same pattern `011`/`012` use for their own blocking ML calls).
4. `GET /api/v1/tts/status` — introspection.
5. `POST /api/v1/tts/speak` — the concrete "any feature can call this"
   surface, made callable over plain HTTP too, not just from other backend
   code. Returns `audio/wav` bytes on success, `503` with a reason when
   unavailable, `422` for blank or over-length (>1000 char) input.
6. `tts_enabled` and `tts_voice` are DB-managed settings (`008_Settings`
   pattern). `tts_voice` — unlike `wake_word_model`/`stt_model`, which stay
   env-only deployment knobs — is genuinely DB-overridable, following
   `app_name`/`default_theme`'s pattern instead: voice choice is a
   real per-deployment preference "voice selection exposed via Settings"
   asks for, not just infra config. Both are still read once at startup
   (documented limitation, same as `wake_word_enabled`/`stt_enabled`).

## Non-goals

No streaming audio response (Piper's own `synthesize()` generator API
supports chunked output, and `TtsEngine` could grow a `synthesize_stream()`
method later without redesigning anything — deliberately not built now,
since the task allowed either full audio or a stream and the full-buffer
form is simpler and more directly testable), no personality/voice-cloning,
no automatic voice selection tied to onboarding's assistant name (the
precondition asked for *consistency* with what `009` exposes, not a new
onboarding step — `009` today only sets name/theme, and adding a voice
picker there is out of scope for `013`), no frontend UI, no WebSocket
audio streaming, no cloud TTS fallback (explicit constraint — on-device
only for core functionality).

## Non-functional Requirements

- Cross-platform: the backend boots identically on Raspberry Pi, Linux,
  Windows, and Docker whether or not the `voice` extra (now including
  `piper-tts`) is installed.
- No paid services required — Piper is free to use; see the licensing note
  above for the GPL/opt-in nuance.
- Independently testable without any real audio hardware or the optional
  ML dependency — see Test Plan. TTS needs no *input* audio hardware at
  all (unlike `011`/`012`), only an optional output device to actually
  play the result, which this feature doesn't manage (it returns bytes;
  playback is a client/future-feature concern).
- Fails safely: a missing dependency, a voice that fails to download/load,
  or a genuine synthesis error never crashes the backend — the first two
  degrade to a `reason`-carrying status at startup; the third is a per-call
  error FastAPI turns into a 500 without taking down the process.

## Backend Design

New files in the existing `backend/app/core/voice/` package:

- `tts_engine.py` — `TtsEngine` (lazy `piper` import, download-if-missing
  via subprocess, `PiperVoice.load()`), `write`-free `synthesize(text) ->
  bytes` (uses `io.BytesIO()` as the "file object" Piper's
  `synthesize_wav()` writes into — no temp file needed, unlike `012`'s STT
  engine which genuinely needs a real path), `TtsUnavailable`.
- `tts_runtime.py` — `TtsRuntime`: `models_dir` is a constructor parameter
  (env-only, safe at `create_app()` time); `voice` is a parameter of
  `start(enabled=..., voice=...)` instead, resolved in `lifespan()` from
  the *effective* settings — this is a deliberate split from `011`/`012`'s
  runtimes, which only needed to defer `enabled`. `tts_voice` itself is
  DB-overridable, so it can't be baked into the constructor either.

`main.py` wiring: `create_app()` constructs `TtsRuntime(models_dir=...)`
(no DB access, always safe — same reasoning as `011`/`012`). `lifespan()`
resolves `tts_enabled` *and* `tts_voice` from the same single
`SettingsService.get_effective_settings()` call already used for the other
two runtimes, then `await tts_runtime.start(enabled=..., voice=...)`, in
its own try/except so a TTS startup failure can't block wake-word/STT (or
vice versa). Shutdown order: TTS, then STT, then wake-word, then the
scheduler — TTS has no dependents, so it's stopped first.

## Database

None. `tts_enabled`/`tts_voice` reuse the existing generic `settings`
key/value table (`008_Settings`) — no new model, no migration.

## APIs

- `GET /api/v1/tts/status` → `{enabled, available, voice, reason}`.
- `POST /api/v1/tts/speak` → body `{"text": str}` (non-blank, ≤1000 chars),
  returns raw `audio/wav` bytes on success; `503` (with `reason` in the
  error detail) when unavailable; `422` for invalid input.
- `GET /api/v1/settings` / `PATCH /api/v1/settings` gain `tts_enabled`
  (read/write) and `tts_voice` (read/write, independent of
  `wake_word_enabled`/`stt_enabled` — an operator can run STT without TTS,
  or vice versa).

## WebSocket Events

None — TTS is a synchronous request/response service, not an event
producer. A future feature wanting to speak a response calls `synthesize()`
directly; there's nothing to subscribe to.

## Configuration

New env-only `Settings` fields (`backend/app/core/config.py`):

| Setting | Env var | Default | DB-overridable? |
|---|---|---|---|
| Voice | `TTS_VOICE` | `en_US-lessac-low` | **Yes** — via `PATCH /api/v1/settings` (`tts_voice`) |
| Model cache directory | `TTS_MODELS_DIR` | `./data/piper-voices` (native); fixed to a path inside the `backend-data` volume in Docker | No — infra path, same tier as `DATABASE_URL` |

`en_US-lessac-low` is the default deliberately: the "low" quality tier
synthesizes 3-5x faster than "high" on constrained hardware (a real
trade-off, same honesty standard `012` set for its own model sizing — see
`docs/architecture/07_DEPLOYMENT.md`), and "lessac" is the voice used
throughout Piper's own reference documentation.

`tts_enabled` is DB-managed (`008_Settings` pattern) — see APIs above.

## Test Plan

- **Unit** (`tests/unit/test_tts_runtime.py`): `TtsRuntime` driven by a
  small fake engine — disabled via settings; a crash-free degrade when
  unavailable; `synthesize()` raising `TtsUnavailable` when not available;
  a successful call returning the engine's bytes verbatim, asserted to be
  **structurally valid WAV** (`wave.open()` succeeds, correct channel
  count, non-zero frames) — not a subjective quality check, per this
  feature's explicit test-plan constraint. The fake engine's canned output
  reuses `tests/fixtures/sample_utterance.wav` (the same synthetic fixture
  `012` introduced), avoiding a second binary fixture for the same
  structural-validity purpose. One test
  (`test_missing_voice_dependencies_degrade_gracefully_instead_of_raising`)
  relies on `piper-tts` being genuinely absent in this venv — not a
  simulated `ImportError`.
- **Integration** (`tests/integration/test_tts_api.py`): status/speak
  endpoints through `TestClient`, including a real end-to-end check
  (`create_app()` → `lifespan()` → `SettingsService` → `TtsRuntime.start()`)
  that the wiring degrades correctly; `422` for blank/over-length text;
  `503` with a reason when unavailable; and — unlike `011`/`012`, which
  couldn't cheaply test a full "success" HTTP round-trip — a real success
  test that swaps `app.state.tts_runtime` for one built with an injected
  fake engine *before* the app's lifespan runs, then asserts the full HTTP
  response (status 200, `audio/wav` content-type, structurally valid WAV
  bytes). OpenAPI schema coverage. Existing settings integration tests
  updated for the two new fields.
- **E2E**: not needed — no frontend consumes this yet.

## Manual QA

1. `make backend-dev` (no `voice` extras installed) — confirm the app
   boots normally, `GET /api/v1/tts/status` reports `available: false` with
   a clear `reason`, and `POST /api/v1/tts/speak` returns `503`.
2. `pip install '.[voice]'` (now includes `piper-tts`) — confirm the first
   `synthesize()` call (or app startup) downloads `en_US-lessac-low` once;
   confirm a second restart needs no network (offline-first).
3. `POST /api/v1/tts/speak {"text": "hello from Chintu"}` — confirm 200,
   `audio/wav`, and that the returned file actually plays as speech.
4. `PATCH /api/v1/settings {"tts_voice": "en_US-amy-medium"}`, restart,
   confirm the new voice is downloaded/used.
5. `PATCH /api/v1/settings {"tts_enabled": false}`, restart, confirm
   `status.enabled` is `false` and wake-word/STT are unaffected
   (independent toggles).

## Acceptance Criteria

- Works on Raspberry Pi, Linux, Windows, and Docker — with or without the
  `voice` extra installed.
- No paid services required — on-device only.
- Feature is independently testable without real audio hardware or a
  downloaded ML model; can be exercised with arbitrary input text
  independent of `011`/`012` (per this feature's own precondition).

## Definition of Done

- `backend/app/core/voice/{tts_engine,tts_runtime}.py`.
- `backend/app/api/v1/endpoints/tts.py`, registered in `router.py`.
- `Settings.tts_voice`/`tts_models_dir` — documented in both
  `.env.example` files, with the GPL licensing note prominent in both.
- `domain/settings.py`/`services/settings_service.py`: `tts_enabled`,
  `tts_voice` (DB-overridable, unlike the other two features' model knobs).
- `api/v1/endpoints/settings.py` updated accordingly.
- `backend/pyproject.toml`: `piper-tts` added to the existing `voice`
  extras group, with the GPL-3.0-or-later note.
- `docker-compose.yml`: `TTS_VOICE` passed through; `TTS_MODELS_DIR` fixed
  (not user-templated, like `PLUGINS_DIR`/`DATABASE_URL`) to a path inside
  the existing `backend-data` volume so downloaded voices persist.
- Backend tests: `tests/unit/test_tts_runtime.py`,
  `tests/integration/test_tts_api.py`, plus updates to
  `tests/integration/test_settings_api.py` for the two new fields. 92%
  backend statement coverage; the remaining gap is almost entirely
  `core/voice/{audio,engine,stt_engine,tts_engine}.py`'s real
  `sounddevice`/`openwakeword`/`pywhispercpp`/`piper-tts` integration lines
  (untestable without those optional dependencies installed — the same
  class of deliberate gap `010`-`012` already established) plus a handful
  of defensive catch-blocks in `main.py`'s lifespan.
- `make lint && make test` green (backend + frontend; frontend untouched
  by this feature).

## Sources

- [OHF-Voice/piper1-gpl (GitHub)](https://github.com/OHF-Voice/piper1-gpl) — current maintained repo, GPL-3.0-or-later license, Python API (`PiperVoice.load()`, `synthesize_wav()`, streaming `synthesize()`), CLI (`piper.download_voices`, `--data-dir`).
- [piper-tts on PyPI](https://pypi.org/project/piper-tts/) — package metadata, license, `Python >=3.9`.
- License history: original `rhasspy/piper` was MIT (created Jan 2023), archived read-only Oct 2025; development moved to the GPL-3.0 `OHF-Voice/piper1-gpl` fork in March 2025.
- [rhasspy/piper-voices (Hugging Face)](https://huggingface.co/rhasspy/piper-voices) — voice model licensing (mostly MIT dataset shell, some individual voices CC BY 4.0 or research-only).
- Community benchmarks on Piper's Raspberry Pi performance and quality-tier trade-offs (low tier 3-5x faster than high) — see `docs/architecture/07_DEPLOYMENT.md`'s "Text-to-Speech" section for full citations.

## Git

Branch `feature/013-text-to-speech` (on top of `feature/012-speech-to-text`).
Conventional commits. CHANGELOG updated.
