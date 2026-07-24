# 032 Multilingual

## Status: Done

Closes out Phase 2 (Voice Pipeline). Two things landed together, both
driven by the single `default_language` setting `031_Voice_Settings`
already made DB-overridable:

1. **Backend**: confirms and tests (rather than re-architects — `012`'s
   Whisper.cpp integration and `013`'s Piper integration already support
   multilingual models) that STT/TTS work end-to-end for a language other
   than English. English and Spanish (`es-ES`) are this repo's two
   verified languages, covered by unit and integration tests.
2. **Frontend**: i18n for the dashboard's own UI strings — nothing existed
   before this feature (confirmed by checking `frontend-dashboard/` for
   any existing i18n scaffolding first, per this feature's own
   precondition). A new `src/i18n/` module translates the whole UI into
   English and Spanish, driven by the *same* `default_language` setting —
   not a second, separate "UI language" setting.

## Objective

Let a non-English-speaking household actually use Digital Chintu: STT
transcribes their language, TTS can speak a matching voice, and the
dashboard itself displays in their language — all from one Settings
control, without any paid translation/cloud service.

## User Stories

- As a Spanish-speaking user, I set my language to Spanish once in
  Settings and the *entire* dashboard (nav, dashboard widgets, Settings
  itself, onboarding, the conversation view) displays in Spanish — not
  just the voice pipeline.
- As an operator, `PATCH /api/v1/settings {"default_language": "es-ES"}`
  actually changes what language whisper.cpp transcribes in, not just a
  stored-but-unused string.
- As an operator picking a Spanish TTS voice, the Settings page suggests a
  couple of known-good Piper voices for my chosen language instead of
  requiring a trip to Piper's full catalog for every deployment.
- As a developer, adding a third UI language later means adding one more
  entry to `src/i18n/translations.ts` (checked at compile time against the
  English dictionary's key set) — not touching every component again.

## Functional Requirements

1. `backend/app/core/voice/stt_runtime.py`'s `_whisper_language()` (added
   in `031_Voice_Settings`) is exercised end-to-end for Spanish, not just
   generically: `tests/unit/test_stt_runtime.py` parametrizes the
   engine-construction test over English, Spanish, and Hindi, and
   `tests/integration/test_multilingual_api.py` proves a full Spanish
   configuration (`default_language`, `stt_model`, `tts_voice` together)
   round-trips through `GET`/`PATCH /api/v1/settings` and
   `GET /api/v1/config`.
2. `frontend-dashboard/src/i18n/`:
   - `translations.ts` — English (`en`) is the canonical dictionary;
     Spanish (`es`) is checked against it via `satisfies Record<TranslationKey,
     string>`, so a missing key is a compile error, not a silent fallback.
     Also holds `INTL_TAG` (locale -> full BCP-47 tag, for `Intl`/`Date`
     formatting) and `RECOMMENDED_TTS_VOICES` (a small curated language ->
     Piper voice-name list).
   - `I18nContext.ts` / `useTranslation.ts` / `I18nProvider.tsx` — same
     three-file split `theme/` already established (context object,
     provider component, consumer hook — enforced by this repo's
     `react-refresh/only-export-components` lint rule). `I18nContext`'s
     default value is a **real English translator**, not `undefined` —
     unlike `ThemeContext` (which throws outside its provider, since
     missing theme wiring is a genuine bug), missing i18n wiring safely
     means "English", which is exactly right for isolated component tests
     and doesn't require every existing test file to be updated.
   - `I18nProvider` derives the active locale from `useSettings()`'s
     `default_language` (primary subtag only — "es" from "es-ES"),
     falling back to English for a value this dashboard has no
     translations for. Mounted once in `main.tsx`, alongside `ThemeProvider`.
3. Every component with user-facing text now calls `useTranslation()`'s
   `t()` — navigation, theme toggle, health status, dashboard (greeting,
   clock, placeholders), Settings (including the `031` Voice section),
   onboarding, 404/error pages, the app shell, and the full Conversation
   UI (`014`) — including the *dynamic* status messages generated inside
   `useConversation.ts` (e.g. "Heard: {text}. Thinking."), threaded via a
   ref (see Non-functional Requirements — locale changes must not tear
   down a live WebSocket connection).
4. `ClockWidget` formats the time/date using the active locale's full
   `Intl` tag (`INTL_TAG`), not a hardcoded/environment-default one — a
   concrete, easily-verified sign that this is real `Intl`-level i18n, not
   just swapped static strings.
5. `SettingsPage`'s "Text-to-speech voice" field shows a
   "Recommended for this language: ..." hint computed from whichever
   language is currently drafted in the form (not the dashboard's own
   active display language), using `RECOMMENDED_TTS_VOICES`.

## Non-goals

No third UI language in this pass (architecture supports adding one —
`translations.ts` + `SUPPORTED_LOCALES` — but only English/Spanish are
actually translated and verified here). No machine/cloud translation of
any kind — every string is hand-translated, checked in as static
dictionaries (explicit constraint: no paid service required for core
functionality). No per-user language preference (`037_User_Profiles`,
not started) — one household-wide `default_language`, same as every other
Settings-managed value. No RTL layout support. No locale-aware number
formatting beyond `ClockWidget`'s date/time (no other numeric UI exists
yet to localize). No automatic language detection from the browser —
the dashboard's language is only ever what `default_language` says.

## Non-functional Requirements

- Cross-platform: no OS-specific behavior; same guarantee every other
  Phase 2 feature already provides.
- No paid services required — static translation dictionaries, not a
  translation API.
- Dark and light themes supported — i18n is orthogonal to theming, no
  interaction between the two.
- Independently testable without real audio hardware, the `voice` extras,
  or a real translation service.
- Changing the language setting must not disrupt an active voice-pipeline
  WebSocket connection: `useConversation.ts` reads the translator via a
  ref (`tRef.current(...)`), not as a dependency of its callbacks/effects
  — otherwise every language-setting save would tear down and reconnect a
  live socket, a real regression this feature had to explicitly design
  around (see its own code comment).

## Backend Design

No new backend modules. `031_Voice_Settings` already built everything the
backend side of this feature needs (`default_language` DB-overridable,
piped into `SttEngine` via `SttRuntime._whisper_language()`, `stt_model`'s
multilingual options, `tts_voice` free-text). This feature's backend work
is exclusively **test coverage** proving that machinery for a second,
concrete language (Spanish) — see Test Plan.

## Database

None. Reuses the existing `settings` table; no new keys.

## APIs

None new. `GET`/`PATCH /api/v1/settings` and `GET /api/v1/config` are
unchanged in shape — this feature only adds test coverage proving
`default_language` genuinely drives behavior for a non-English value.

## WebSocket Events

None new. `014_Conversation_UI`'s `GET /api/v1/ws/conversation` is
unaffected — its messages are already plain data (transcript text,
trigger, timestamps); the *display* of that data is what's now
translated, entirely client-side.

## Configuration

None new. `default_language` (`008`/`012`/`031`) remains the single
source of truth — this feature adds no parallel "UI language" setting.

## Test Plan

- **Backend unit** (`tests/unit/test_stt_runtime.py`): the existing
  `_whisper_language()`/engine-construction tests now explicitly
  parametrize over English and Spanish (plus Hindi, retained from `031`)
  rather than only implicitly covering "some non-English tag".
- **Backend integration** (`tests/integration/test_multilingual_api.py`,
  new): a full Spanish configuration (`default_language`, `stt_model`,
  `tts_voice` together) through `PATCH`/`GET /api/v1/settings` and
  `GET /api/v1/config`; switching back to English is just a normal
  update; a multilingual STT model paired with a non-English language is
  accepted without cross-validation (whisper.cpp's own job, not this
  API's).
- **Frontend unit**: `i18n.test.tsx` (new) — `resolveLocale`'s subtag
  extraction/case-insensitivity/fallback behavior, `useTranslation()`
  outside any provider (defaults to English, doesn't throw),
  interpolation (including an unmatched placeholder left untouched rather
  than crashing), and `I18nProvider` actually switching locale once
  settings resolve (and falling back to English for an unsupported
  language). `greeting.test.ts` updated (now asserts translation *keys*,
  since `getGreeting` returns a `TranslationKey` for the caller to
  translate, not a hardcoded string). `ClockWidget.test.tsx` updated to
  assert against an explicit `en-US` tag (matching the component's own
  now-explicit `Intl` tag) instead of the test runner's ambient locale.
- **Frontend integration** (`App.test.tsx`): a new end-to-end test
  renders the whole app with `default_language: "es-ES"` and asserts
  translated text renders correctly across the dashboard greeting,
  sidebar nav labels, and the Settings page (heading, a field label, the
  Voice section heading) — proving real translation, not just that the
  mechanism exists in isolation. Every other existing test in this file
  (and every other component test in the repo) required **no changes** —
  the default-English-context design means untouched tests keep seeing
  English, exactly as before.

## Manual QA

1. `PATCH /api/v1/settings {"default_language": "es-ES", "stt_model": "small", "tts_voice": "es_ES-davefx-medium"}`.
2. Reload the dashboard — confirm nav labels, dashboard greeting/widgets,
   and the Settings page itself now render in Spanish.
3. Confirm `ClockWidget` shows a Spanish-formatted date (e.g. "viernes, 24
   de julio de 2026" rather than "Friday, July 24, 2026").
4. With the `voice` extras installed and a real microphone: speak in
   Spanish, confirm the transcript is accurate (whisper.cpp actually
   transcribing in Spanish, not just accepting the setting).
5. `PATCH /api/v1/settings {"default_language": "en-US", ...}` — confirm
   the dashboard reverts to English immediately on next load, and the
   voice pipeline keeps working uninterrupted (no dropped WebSocket
   connection) while on the Conversation page during the change.

## Acceptance Criteria

- Works on Raspberry Pi, Linux, Windows, and Docker.
- Dark and light themes supported.
- No paid services required — static translation dictionaries only.
- Feature is independently testable without real audio hardware, the
  `voice` extras, or any translation API.

## Definition of Done

- Backend: `tests/unit/test_stt_runtime.py` (parametrized for Spanish),
  `tests/integration/test_multilingual_api.py` (new).
- Frontend: `src/i18n/{translations,I18nContext,I18nProvider,useTranslation}.ts(x)`
  (new); every component with user-facing text updated to call `t()`;
  `main.tsx` wraps the app in `I18nProvider`; `ClockWidget`/`greeting.ts`
  made locale-aware.
- Frontend tests: `i18n.test.tsx` (new), `greeting.test.ts`/
  `ClockWidget.test.tsx` (updated), `App.test.tsx` (new Spanish
  end-to-end test) — full suite green (161 tests), no existing test
  required modification beyond the two noted above (both changed for
  reasons independent of i18n's default-fallback design: `greeting.ts`'s
  return type changed, and `ClockWidget`'s locale tag became explicit).
- `make lint && make test` green (backend + frontend, modulo the same 9
  pre-existing environment-dependent backend test failures documented
  since `031` — this dev venv has the `voice` extras genuinely installed).
- `ROADMAP.md`'s Phase 2 table confirmed fully closed: `011`-`014`, `031`,
  `032` all Done.

## Sources

- Existing Piper/whisper.cpp multilingual support — see
  `docs/features/012_Speech_To_Text.md`, `013_Text_To_Speech.md`, and
  `031_Voice_Settings.md` for the underlying model/language plumbing this
  feature builds test coverage on top of, rather than re-implementing.

## Git

Branch `feature/032-multilingual` (on top of `feature/031-voice-settings`).
Conventional commits. CHANGELOG updated.
