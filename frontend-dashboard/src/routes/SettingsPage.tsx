import { useEffect, useState } from 'react'
import type { FormEvent } from 'react'
import { useSettings } from '../api/useSettings'
import type { SttModel, ThemePreference, WakeWordModel } from '../api/settings'
import { Button } from '../components/ui/Button'
import { Card } from '../components/ui/Card'
import { Heading } from '../components/ui/Heading'
import { LinkButton } from '../components/ui/LinkButton'
import { RangeField } from '../components/ui/RangeField'
import { SelectField } from '../components/ui/SelectField'
import { Skeleton } from '../components/ui/Skeleton'
import { Text } from '../components/ui/Text'
import { TextField } from '../components/ui/TextField'

const THEME_OPTIONS: { value: ThemePreference; label: string }[] = [
  { value: 'system', label: 'Match system' },
  { value: 'light', label: 'Light' },
  { value: 'dark', label: 'Dark' },
]

// Only the four pretrained openWakeWord models exist today — none matches
// an arbitrary assistant name, so this (not a free-text wake phrase) is the
// real choice being made. See docs/features/031_Voice_Settings.md.
const WAKE_WORD_OPTIONS: { value: WakeWordModel; label: string }[] = [
  { value: 'hey_jarvis', label: 'Hey Jarvis' },
  { value: 'hey_mycroft', label: 'Hey Mycroft' },
  { value: 'alexa', label: 'Alexa' },
  { value: 'hey_rhasspy', label: 'Hey Rhasspy' },
]

const LISTENING_MODE_OPTIONS = [
  { value: 'true', label: 'Always listening' },
  { value: 'false', label: 'Push-to-talk only' },
]

const ENABLED_OPTIONS = [
  { value: 'true', label: 'Enabled' },
  { value: 'false', label: 'Disabled' },
]

// A curated subset of whisper.cpp's model catalog — see
// backend/app/core/config.py's SttModel for why medium/large aren't offered.
const STT_MODEL_OPTIONS: { value: SttModel; label: string }[] = [
  { value: 'tiny.en', label: 'Tiny (English only) — fastest, recommended for Raspberry Pi' },
  { value: 'tiny', label: 'Tiny (multilingual)' },
  { value: 'base.en', label: 'Base (English only)' },
  { value: 'base', label: 'Base (multilingual)' },
  { value: 'small.en', label: 'Small (English only) — needs more RAM' },
  { value: 'small', label: 'Small (multilingual) — needs more RAM' },
]

export function SettingsPage() {
  const { state, saveState, save } = useSettings()
  const [appNameDraft, setAppNameDraft] = useState('')
  const [themeDraft, setThemeDraft] = useState<ThemePreference>('system')
  const [wakeWordModelDraft, setWakeWordModelDraft] = useState<WakeWordModel>('hey_jarvis')
  const [wakeWordSensitivityDraft, setWakeWordSensitivityDraft] = useState(0.5)
  const [wakeWordEnabledDraft, setWakeWordEnabledDraft] = useState(true)
  const [sttEnabledDraft, setSttEnabledDraft] = useState(true)
  const [sttModelDraft, setSttModelDraft] = useState<SttModel>('tiny.en')
  const [languageDraft, setLanguageDraft] = useState('')
  const [ttsEnabledDraft, setTtsEnabledDraft] = useState(true)
  const [ttsVoiceDraft, setTtsVoiceDraft] = useState('')

  useEffect(() => {
    if (state.kind === 'success') {
      setAppNameDraft(state.data.app_name)
      setThemeDraft(state.data.default_theme)
      setWakeWordModelDraft(state.data.wake_word_model)
      setWakeWordSensitivityDraft(state.data.wake_word_sensitivity)
      setWakeWordEnabledDraft(state.data.wake_word_enabled)
      setSttEnabledDraft(state.data.stt_enabled)
      setSttModelDraft(state.data.stt_model)
      setLanguageDraft(state.data.default_language)
      setTtsEnabledDraft(state.data.tts_enabled)
      setTtsVoiceDraft(state.data.tts_voice)
    }
  }, [state])

  function handleSubmit(event: FormEvent) {
    event.preventDefault()
    void save({
      app_name: appNameDraft,
      default_theme: themeDraft,
      wake_word_model: wakeWordModelDraft,
      wake_word_sensitivity: wakeWordSensitivityDraft,
      wake_word_enabled: wakeWordEnabledDraft,
      stt_enabled: sttEnabledDraft,
      stt_model: sttModelDraft,
      default_language: languageDraft,
      tts_enabled: ttsEnabledDraft,
      tts_voice: ttsVoiceDraft,
    })
  }

  return (
    <div className="space-y-6">
      <Heading level={1}>Settings</Heading>

      {state.kind === 'loading' && (
        <Card>
          <div className="space-y-3" role="status">
            <span className="sr-only">Loading settings…</span>
            <Skeleton className="h-9 w-full" />
            <Skeleton className="h-9 w-full" />
          </div>
        </Card>
      )}

      {state.kind === 'error' && (
        <Card>
          <p className="text-red-600 dark:text-red-400" role="alert">
            Could not load settings. Is the backend running?
          </p>
        </Card>
      )}

      {state.kind === 'success' && (
        <form onSubmit={handleSubmit} className="space-y-6" noValidate>
          <Card className="space-y-4">
            <TextField
              label="Assistant name"
              description="Shown throughout the app and used in voice/greeting features."
              value={appNameDraft}
              onChange={(event) => setAppNameDraft(event.target.value)}
              maxLength={64}
              required
            />

            <SelectField
              label="Theme"
              description="The default for a browser that hasn't chosen light or dark itself yet."
              options={THEME_OPTIONS}
              value={themeDraft}
              onChange={(event) => setThemeDraft(event.target.value as ThemePreference)}
            />
          </Card>

          <Card className="space-y-4">
            <Heading level={2}>Voice</Heading>

            <SelectField
              label="Wake word"
              description="Which pretrained wake word the assistant listens for."
              options={WAKE_WORD_OPTIONS}
              value={wakeWordModelDraft}
              onChange={(event) => setWakeWordModelDraft(event.target.value as WakeWordModel)}
            />

            <RangeField
              label="Wake word sensitivity"
              description="Higher catches more wake words, but risks more false triggers."
              valueLabel={`${Math.round(wakeWordSensitivityDraft * 100)}%`}
              min={0}
              max={1}
              step={0.05}
              value={wakeWordSensitivityDraft}
              onChange={(event) => setWakeWordSensitivityDraft(Number(event.target.value))}
            />

            <SelectField
              label="Listening mode"
              description="Always listening reacts to the wake word on its own; push-to-talk only reacts when you press the button."
              options={LISTENING_MODE_OPTIONS}
              value={wakeWordEnabledDraft ? 'true' : 'false'}
              onChange={(event) => setWakeWordEnabledDraft(event.target.value === 'true')}
            />

            <SelectField
              label="Speech-to-text"
              description="Turns your speech into text after a wake. Push-to-talk (above) always works regardless."
              options={ENABLED_OPTIONS}
              value={sttEnabledDraft ? 'true' : 'false'}
              onChange={(event) => setSttEnabledDraft(event.target.value === 'true')}
            />

            <SelectField
              label="Speech-to-text model"
              description="Larger models are more accurate but need more RAM and time — see docs/architecture/07_DEPLOYMENT.md."
              options={STT_MODEL_OPTIONS}
              value={sttModelDraft}
              onChange={(event) => setSttModelDraft(event.target.value as SttModel)}
            />

            <TextField
              label="Speech-to-text language"
              description="A BCP-47-style tag, e.g. 'en' or 'en-US', used to transcribe speech correctly."
              value={languageDraft}
              onChange={(event) => setLanguageDraft(event.target.value)}
              maxLength={16}
              required
            />

            <SelectField
              label="Text-to-speech"
              description="Speaks responses back out loud."
              options={ENABLED_OPTIONS}
              value={ttsEnabledDraft ? 'true' : 'false'}
              onChange={(event) => setTtsEnabledDraft(event.target.value === 'true')}
            />

            <TextField
              label="Text-to-speech voice"
              description="A Piper voice name, e.g. 'en_US-lessac-low' — browse voices at huggingface.co/rhasspy/piper-voices."
              value={ttsVoiceDraft}
              onChange={(event) => setTtsVoiceDraft(event.target.value)}
              maxLength={64}
              required
            />
          </Card>

          <div className="flex items-center gap-3">
            <Button type="submit" loading={saveState.kind === 'saving'}>
              Save
            </Button>
            {saveState.kind === 'success' && (
              <Text variant="muted" role="status">
                Saved.
              </Text>
            )}
            {saveState.kind === 'error' && (
              <Text variant="body" role="alert" className="text-red-600 dark:text-red-400">
                Could not save settings.
              </Text>
            )}
          </div>
        </form>
      )}

      <div>
        <LinkButton to="/onboarding" variant="ghost" size="sm">
          Run setup again
        </LinkButton>
      </div>
    </div>
  )
}
