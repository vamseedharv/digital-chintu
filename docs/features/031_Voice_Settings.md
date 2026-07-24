# 031 Voice Settings

## Status: Done

User-facing controls for the voice pipeline's previously env-only/hidden
knobs, extending `008_Settings`'s existing DB-backed override mechanism
(`SettingKey`/`EffectiveSettings`/`SettingsService`/`GET`&`PATCH /api/v1/
settings`) rather than building a parallel one: wake-word model/sensitivity,
speech-to-text model/language, always-listening vs. push-to-talk mode, and
text-to-speech voice are now all readable and writable through the existing
Settings API, and editable through a new "Voice" section on the existing
Settings page (`frontend-dashboard/src/routes/SettingsPage.tsx`) — not a
separate route.

## Objective

Let an operator tune the voice pipeline (`011`-`014`) without editing `.env`
and restarting by hand for every change, using the same Settings surface
that already manages `app_name`/`default_theme`/`tts_voice`/etc.

## User Stories

- As an operator, I open Settings and see a "Voice" section alongside the
  existing assistant/theme fields — not a separate page to hunt for.
- As an operator, I pick which of the four pretrained wake words the
  assistant listens for, and adjust how sensitive detection is, without
  touching `WAKE_WORD_MODEL`/`WAKE_WORD_SENSITIVITY` env vars directly.
- As an operator without a wake-word-capable setup (or who just prefers it),
  I switch to "push-to-talk only" mode — the existing `wake_word_enabled`
  toggle (`011`), now actually surfaced in the UI instead of API-only.
- As an operator, I choose a speech-to-text model (accuracy vs. resource
  trade-off) and the language it transcribes in, and see that language
  actually affect transcription, not just get stored inertly.
- As an operator, I change the TTS voice from the same page `013` already
  made DB-overridable but never gave a UI control.
- As a developer, every new field follows `008`'s exact pattern (a
  `SettingKey`, an `EffectiveSettings` field, a `SettingsService` resolve/
  update pair, a `SettingsResponse`/`SettingsUpdate` field) — no new
  mechanism, no new database table.

## Functional Requirements

1. `backend/app/core/config.py` gains two new enums — `WakeWordModel`
   (`alexa`/`hey_mycroft`/`hey_jarvis`/`hey_rhasspy`, the four models
   openWakeWord actually ships) and `SttModel` (a curated `tiny`/`tiny.en`/
   `base`/`base.en`/`small`/`small.en`, matching
   `docs/architecture/07_DEPLOYMENT.md`'s sizing table; medium/large
   deliberately excluded as "desktop/server hardware only"). `Settings.
   wake_word_model`/`Settings.stt_model` are now typed against these
   enums instead of a bare `str`, rejecting unknown values at the env layer
   too, not just the API layer.
2. Four settings become genuinely DB-overridable, following `tts_voice`'s
   exact precedent (a `SettingKey`, an `EffectiveSettings` field, a
   `SettingsService` update method): `wake_word_model`, `wake_word_
   sensitivity`, `stt_model`, `default_language`. `wake_word_enabled`/
   `stt_enabled`/`tts_enabled`/`tts_voice` already existed server-side
   (`008`/`011`-`013`) but had no Settings UI control until now.
3. `WakeWordRuntime`/`SttRuntime` (`backend/app/core/voice/{runtime,
   stt_runtime}.py`) move `model_name`/`sensitivity` (wake-word) and
   `model_name`/`language` (STT) from constructor parameters to `start()`
   parameters — the same deferral `013_Text_To_Speech` already established
   for `TtsRuntime`'s `voice`, necessary for the same reason: a value
   resolved from the DB can't be baked into a constructor called before the
   database is reachable (see `main.py`'s `create_app()`/`lifespan()`
   split). `main.py` resolves all four from `SettingsService.
   get_effective_settings()` in `lifespan()`, same pattern as the existing
   `tts_enabled`/`tts_voice` wiring.
4. `SttEngine` (`backend/app/core/voice/stt_engine.py`) accepts a
   `language` parameter, passed to `pywhispercpp`'s `Model(...,
   language=...)` — whisper.cpp only understands a bare ISO 639-1/639-2
   code ("en", "hi"), so `SttRuntime`'s `_whisper_language()` strips the
   region subtag from the stored BCP-47 tag ("en-US" -> "en") at the point
   of use, not in storage (`default_language` stays a full BCP-47 tag
   everywhere else — `/config`, validation, display).
5. `GET /api/v1/config`'s `default_language` now reflects the DB override
   too (previously always the env default — see its own prior "doesn't
   have an override yet" note, now obsolete).
6. `frontend-dashboard/src/routes/SettingsPage.tsx` gains a second `Card`
   ("Voice") inside the *same* `<form>`/Save button as the existing
   assistant-identity fields — one save submits the whole page, not a
   separate save flow per section. A new `components/ui/RangeField.tsx`
   primitive (mirroring `TextField`/`SelectField`'s label+description+
   `useId()` pattern) renders wake-word sensitivity as a native `<input
   type="range">` with a live percentage readout.

## Non-goals

No custom wake-word training (the four pretrained models are the entire
enumerable choice — see `docs/architecture/07_DEPLOYMENT.md`'s "Wake
phrase vs. acoustic model"), no hot-reload of any of these settings (same
documented limitation `wake_word_enabled`/`stt_enabled`/`tts_enabled`
already have — a change takes effect on next backend restart, not live),
no medium/large STT models (curated list only, see Functional Requirements
above), no full multilingual UX — `default_language` now genuinely drives
STT transcription language, but broader multilingual concerns (UI
localization, per-language TTS voice selection, multi-language wake models)
are `032_Multilingual`'s job, not started.

## Non-functional Requirements

- Cross-platform: no OS-specific behavior; works on Raspberry Pi, Linux,
  Windows, and Docker exactly as `008`/`011`-`014` already do.
- No paid services required.
- Dark and light themes supported — the new "Voice" section and
  `RangeField` reuse existing `Card`/`Heading`/`SelectField`/`TextField`
  styling, no new tokens.
- Independently testable without real audio hardware or the `voice`
  extras: backend tests drive `SettingsService`/the API directly (same
  fail-soft fixture-driven approach `008`/`011`-`013` already use);
  frontend tests mock `fetch` with a full `SettingsResponse` fixture.
- Backward compatible: every existing `GET`/`PATCH /api/v1/settings`
  consumer keeps working — all ten new/newly-exposed fields are additive,
  none renamed or removed; `SettingsUpdate` stays a partial update (omitted
  fields unchanged).

## Backend Design

- `app/core/validation.py`: `validate_language_tag()` extracted as a
  shared helper (previously duplicated inline in `config.py`) — now used
  by both `Settings.default_language`'s env-layer validator and
  `SettingsUpdate.default_language`'s API-layer validator, so the BCP-47
  regex can't drift between them.
- `app/core/config.py`: `WakeWordModel`/`SttModel` enums (see Functional
  Requirements #1).
- `app/domain/settings.py`: four new `SettingKey` members; four new
  `EffectiveSettings` fields.
- `app/services/settings_service.py`: `_float_override()` helper
  (mirrors the existing `_bool_override()`) for `wake_word_sensitivity`;
  four new `update_*` methods, matching `update_tts_voice`'s exact shape.
- `app/api/v1/endpoints/settings.py`: four new `SettingsResponse`/
  `SettingsUpdate` fields — `wake_word_model`/`stt_model` typed against
  the new enums (automatic 422 on an unknown value, no custom validator
  needed), `wake_word_sensitivity` with `Field(ge=0.0, le=1.0)`,
  `default_language` with a `field_validator` reusing `validate_language_
  tag`.
- `app/api/v1/endpoints/config.py`: `default_language` now sourced from
  `effective.default_language` instead of the raw env `Settings` object.
- `app/core/voice/{runtime,stt_runtime,stt_engine}.py`: the `start()`
  deferral and `language` plumbing (see Functional Requirements #3-4).
- `app/main.py`: `create_app()`'s `WakeWordRuntime`/`SttRuntime`
  constructors drop the now-deferred parameters; `lifespan()` resolves and
  passes them from `effective_settings`, with an env-default fallback if
  settings resolution itself failed (same pattern already used for
  `tts_voice`).
- Incidental fix found while exercising this code end-to-end with the real
  `voice` extras installed (not previously reachable by fixture-driven
  tests): `WakeWordRuntime.start()` never cleared `self._reason` on the
  success path, so `GET /api/v1/wake-word/status` could report
  `listening: true` alongside a stale "wake-word runtime has not started
  yet" reason. One-line fix, covered incidentally by existing tests.

## Database

None. All ten fields (six previously existing, four new) reuse the
existing generic `settings` key/value table (`008_Settings`) — no new
model, no migration.

## APIs

`GET`/`PATCH /api/v1/settings` gain four fields:

| Field | Type | Notes |
|---|---|---|
| `wake_word_model` | enum (`alexa`/`hey_mycroft`/`hey_jarvis`/`hey_rhasspy`) | |
| `wake_word_sensitivity` | float, 0.0-1.0 | |
| `stt_model` | enum (`tiny`/`tiny.en`/`base`/`base.en`/`small`/`small.en`) | |
| `default_language` | string, BCP-47-style | Also now reflected by `GET /api/v1/config` |

`wake_word_enabled`/`stt_enabled`/`tts_enabled`/`tts_voice` were already
part of this API (`008`/`011`-`013`) — unchanged here, just newly exposed
in the frontend.

## WebSocket Events

None new. `014_Conversation_UI`'s `GET /api/v1/ws/conversation` already
reports `wake_word`/`stt`/`tts` availability in its `status` message —
unaffected by this feature (it reads the same runtimes' `.status`
properties, whose shape didn't change).

## Configuration

No new env vars — `WAKE_WORD_MODEL`/`WAKE_WORD_SENSITIVITY`/`STT_MODEL`/
`DEFAULT_LANGUAGE` already existed (`011`/`012`/`008`); they're now also
DB-overridable, same tier as `TTS_VOICE`.

## Test Plan

- **Backend unit**: `test_config.py` (new `WakeWordModel`/`SttModel`
  enum-rejection/acceptance tests, mirroring `Theme`'s existing coverage),
  `test_settings_service.py` (four new `update_*`/resolution tests),
  `test_voice_runtime.py`/`test_stt_runtime.py` (updated for the
  `start()`-parameter refactor — a `_start()` test helper supplies
  defaults so each call site only overrides what it cares about; new
  tests for `_whisper_language()`'s BCP-47-to-whisper-code derivation and
  that `SttRuntime.start()` actually forwards it to a newly constructed
  `SttEngine`, via a monkeypatched capturing fake so no real model loads).
- **Backend integration**: `test_settings_api.py` (all pre-existing
  full-body assertions updated for the four new fields; new tests per
  field: default/patch/persist/reject-invalid), `test_config_api.py` (new
  test proving `default_language` reflects a DB override, replacing the
  now-obsolete "always env-driven" assertion).
- **Frontend unit**: `RangeField.test.tsx` (new primitive — label
  association, value readout, description, onChange, focus ring);
  `SettingsPage.test.tsx` rewritten around a full `SettingsResponse`
  fixture (`baseSettings`) so adding a backend field doesn't force every
  test to change, plus new tests per voice-section control (wake word,
  sensitivity, listening mode, STT model+language, TTS voice) each
  asserting the actual `PATCH` body sent.
- **E2E**: not extended — `014`'s existing settings-page smoke coverage in
  `tests/e2e/smoke.spec.ts` already exercises the save round-trip
  end-to-end; the new fields follow the identical mechanism.

## Manual QA

1. `GET /api/v1/settings` — confirm the four new fields appear with their
   env defaults (`hey_jarvis`, `0.5`, `tiny.en`, `en-US`).
2. `PATCH /api/v1/settings {"wake_word_model": "alexa", "wake_word_
   sensitivity": 0.8}`, restart the backend, confirm `GET /api/v1/
   wake-word/status` reports `model: "alexa"` once listening (requires the
   `voice` extra and a real input device — verified against a real dev
   backend with `openwakeword`/`pywhispercpp`/`piper-tts` installed).
3. Open `/settings` in the dashboard — confirm the "Voice" section renders
   with all seven controls prefilled from the backend, change several,
   click Save once, confirm `GET /api/v1/settings` reflects all changes
   together.
4. `PATCH /api/v1/settings {"default_language": "hi-IN"}` then trigger a
   real transcription — confirm (via backend logs / manual whisper.cpp
   inspection) the language actually passed is `"hi"`, not the full tag.
5. Toggle "Listening mode" to push-to-talk-only, restart, confirm
   `wake_word_enabled` is `false` and the existing push-to-talk endpoint
   still works regardless (unchanged `011` behavior).

## Acceptance Criteria

- Works on Raspberry Pi, Linux, Windows, and Docker.
- Dark and light themes supported.
- No paid services required.
- Feature is independently testable without real audio hardware or the
  `voice` extras.

## Definition of Done

- `backend/app/core/{config,validation}.py`, `app/domain/settings.py`,
  `app/services/settings_service.py`, `app/api/v1/endpoints/{settings,
  config}.py`, `app/core/voice/{runtime,stt_runtime,stt_engine}.py`,
  `app/main.py` — all updated per Backend Design above.
- `frontend-dashboard/src/api/settings.ts` (full field set + `WakeWordModel
  `/`SttModel` types), `components/ui/RangeField.tsx`, `routes/
  SettingsPage.tsx`'s new "Voice" section.
- Backend tests updated/added across `test_config.py`, `test_settings_
  service.py`, `test_settings_api.py`, `test_config_api.py`, `test_voice_
  runtime.py`, `test_stt_runtime.py` — full suite green except the same 9
  pre-existing environment-dependent failures already present before this
  feature (this dev venv has the `voice` extras genuinely installed,
  which several older tests' docstrings document as *requiring their
  absence* to exercise the real fail-soft path — not a regression
  introduced here).
- Frontend tests: `RangeField.test.tsx` (new), `SettingsPage.test.tsx`
  (rewritten) — full suite green (150 tests).
- `make lint && make test` green (backend + frontend, modulo the
  documented pre-existing environment gap above).

## Sources

- `docs/architecture/07_DEPLOYMENT.md`'s "Wake phrase vs. acoustic model"
  and "Speech-to-Text" sections — the enumerable model lists this feature
  builds its `WakeWordModel`/`SttModel` enums from.
- [pywhispercpp (GitHub)](https://github.com/absadiki/pywhispercpp) —
  `Model(..., language=...)` construction-time parameter, confirmed via
  its installed docstring in this dev environment.

## Git

Branch `feature/031-voice-settings` (on top of
`feature/014-conversation-ui-Part1`). Conventional commits. CHANGELOG
updated.
