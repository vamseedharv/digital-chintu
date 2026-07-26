import { useEffect, useState } from 'react'
import type { FormEvent } from 'react'
import { Mic, Palette } from 'lucide-react'
import { useSettings } from '../api/useSettings'
import type {
  ColorTheme,
  GlowIntensity,
  MotionEnergy,
  SttModel,
  ThemePreference,
  WakeWordModel,
} from '../api/settings'
import { Button } from '../components/ui/Button'
import { Card } from '../components/ui/Card'
import { Heading } from '../components/ui/Heading'
import { IconBadge } from '../components/ui/IconBadge'
import { LinkButton } from '../components/ui/LinkButton'
import { RangeField } from '../components/ui/RangeField'
import { SelectField } from '../components/ui/SelectField'
import { Skeleton } from '../components/ui/Skeleton'
import { Text } from '../components/ui/Text'
import { TextField } from '../components/ui/TextField'
import { useTranslation } from '../i18n/useTranslation'
import { RECOMMENDED_TTS_VOICES } from '../i18n/translations'

export function SettingsPage() {
  const { t } = useTranslation()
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
  const [colorThemeDraft, setColorThemeDraft] = useState<ColorTheme>('aurora_violet')
  const [glowIntensityDraft, setGlowIntensityDraft] = useState<GlowIntensity>('balanced')
  const [motionEnergyDraft, setMotionEnergyDraft] = useState<MotionEnergy>('dynamic')
  const [photoFrameEnabledDraft, setPhotoFrameEnabledDraft] = useState(true)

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
      setColorThemeDraft(state.data.color_theme)
      setGlowIntensityDraft(state.data.glow_intensity)
      setMotionEnergyDraft(state.data.motion_energy)
      setPhotoFrameEnabledDraft(state.data.photo_frame_enabled)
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
      color_theme: colorThemeDraft,
      glow_intensity: glowIntensityDraft,
      motion_energy: motionEnergyDraft,
      photo_frame_enabled: photoFrameEnabledDraft,
    })
  }

  const THEME_OPTIONS: { value: ThemePreference; label: string }[] = [
    { value: 'system', label: t('common.theme.system') },
    { value: 'light', label: t('common.theme.light') },
    { value: 'dark', label: t('common.theme.dark') },
  ]

  // Only the four pretrained openWakeWord models exist today — none matches
  // an arbitrary assistant name, so this (not a free-text wake phrase) is
  // the real choice being made. See docs/features/031_Voice_Settings.md.
  const WAKE_WORD_OPTIONS: { value: WakeWordModel; label: string }[] = [
    { value: 'hey_jarvis', label: t('settings.wakeWord.heyJarvis') },
    { value: 'hey_mycroft', label: t('settings.wakeWord.heyMycroft') },
    { value: 'alexa', label: t('settings.wakeWord.alexa') },
    { value: 'hey_rhasspy', label: t('settings.wakeWord.heyRhasspy') },
  ]

  const LISTENING_MODE_OPTIONS = [
    { value: 'true', label: t('settings.listeningMode.always') },
    { value: 'false', label: t('settings.listeningMode.pushToTalk') },
  ]

  const ENABLED_OPTIONS = [
    { value: 'true', label: t('common.enabled') },
    { value: 'false', label: t('common.disabled') },
  ]

  const COLOR_THEME_OPTIONS: { value: ColorTheme; label: string }[] = [
    { value: 'aurora_violet', label: t('settings.colorTheme.auroraViolet') },
    { value: 'sunset_amber', label: t('settings.colorTheme.sunsetAmber') },
    { value: 'emerald_ocean', label: t('settings.colorTheme.emeraldOcean') },
    { value: 'rose_nebula', label: t('settings.colorTheme.roseNebula') },
    { value: 'cyber_lime', label: t('settings.colorTheme.cyberLime') },
    { value: 'midnight_sapphire', label: t('settings.colorTheme.midnightSapphire') },
  ]

  const GLOW_INTENSITY_OPTIONS: { value: GlowIntensity; label: string }[] = [
    { value: 'subtle', label: t('settings.glowIntensity.subtle') },
    { value: 'balanced', label: t('settings.glowIntensity.balanced') },
    { value: 'neon', label: t('settings.glowIntensity.neon') },
  ]

  const MOTION_ENERGY_OPTIONS: { value: MotionEnergy; label: string }[] = [
    { value: 'calm', label: t('settings.motionEnergy.calm') },
    { value: 'dynamic', label: t('settings.motionEnergy.dynamic') },
  ]

  // A curated subset of whisper.cpp's model catalog — see
  // backend/app/core/config.py's SttModel for why medium/large aren't offered.
  const STT_MODEL_OPTIONS: { value: SttModel; label: string }[] = [
    { value: 'tiny.en', label: t('settings.sttModel.tinyEn') },
    { value: 'tiny', label: t('settings.sttModel.tiny') },
    { value: 'base.en', label: t('settings.sttModel.baseEn') },
    { value: 'base', label: t('settings.sttModel.base') },
    { value: 'small.en', label: t('settings.sttModel.smallEn') },
    { value: 'small', label: t('settings.sttModel.small') },
  ]

  // Recommended voices for whatever language is currently drafted in this
  // form (not the dashboard's own active display language) — see
  // i18n/translations.ts's RECOMMENDED_TTS_VOICES. `languageDraft` is
  // guarded defensively (not just typed as always-a-string): it mirrors
  // whatever GET /api/v1/settings returned, and a stale/partial response
  // shouldn't be able to crash the whole page.
  const recommendedVoices =
    RECOMMENDED_TTS_VOICES[(languageDraft || '').split('-')[0]?.toLowerCase() ?? '']

  return (
    <div className="space-y-6">
      <Heading level={1}>{t('settings.title')}</Heading>

      {state.kind === 'loading' && (
        <Card>
          <div className="space-y-3" role="status">
            <span className="sr-only">{t('settings.loadingSrOnly')}</span>
            <Skeleton className="h-9 w-full" />
            <Skeleton className="h-9 w-full" />
          </div>
        </Card>
      )}

      {state.kind === 'error' && (
        <Card>
          <p className="text-red-600 dark:text-red-400" role="alert">
            {t('settings.loadError')}
          </p>
        </Card>
      )}

      {state.kind === 'success' && (
        <form onSubmit={handleSubmit} className="space-y-6" noValidate>
          <Card className="space-y-4">
            <TextField
              label={t('settings.assistantName.label')}
              description={t('settings.assistantName.description')}
              value={appNameDraft}
              onChange={(event) => setAppNameDraft(event.target.value)}
              maxLength={64}
              required
            />

            <SelectField
              label={t('settings.theme.label')}
              description={t('settings.theme.description')}
              options={THEME_OPTIONS}
              value={themeDraft}
              onChange={(event) => setThemeDraft(event.target.value as ThemePreference)}
            />
          </Card>

          <Card className="space-y-4">
            <div className="flex items-center gap-3">
              <IconBadge icon={Palette} accent="violet" />
              <Heading level={2}>{t('settings.appearanceHeading')}</Heading>
            </div>

            <SelectField
              label={t('settings.colorTheme.label')}
              description={t('settings.colorTheme.description')}
              options={COLOR_THEME_OPTIONS}
              value={colorThemeDraft}
              onChange={(event) => setColorThemeDraft(event.target.value as ColorTheme)}
            />

            <SelectField
              label={t('settings.glowIntensity.label')}
              description={t('settings.glowIntensity.description')}
              options={GLOW_INTENSITY_OPTIONS}
              value={glowIntensityDraft}
              onChange={(event) => setGlowIntensityDraft(event.target.value as GlowIntensity)}
            />

            <SelectField
              label={t('settings.motionEnergy.label')}
              description={t('settings.motionEnergy.description')}
              options={MOTION_ENERGY_OPTIONS}
              value={motionEnergyDraft}
              onChange={(event) => setMotionEnergyDraft(event.target.value as MotionEnergy)}
            />

            <SelectField
              label={t('settings.photoFrame.label')}
              description={t('settings.photoFrame.description')}
              options={ENABLED_OPTIONS}
              value={photoFrameEnabledDraft ? 'true' : 'false'}
              onChange={(event) => setPhotoFrameEnabledDraft(event.target.value === 'true')}
            />
          </Card>

          <Card className="space-y-4">
            <div className="flex items-center gap-3">
              <IconBadge icon={Mic} accent="cyan" />
              <Heading level={2}>{t('settings.voiceHeading')}</Heading>
            </div>

            <SelectField
              label={t('settings.wakeWord.label')}
              description={t('settings.wakeWord.description')}
              options={WAKE_WORD_OPTIONS}
              value={wakeWordModelDraft}
              onChange={(event) => setWakeWordModelDraft(event.target.value as WakeWordModel)}
            />

            <RangeField
              label={t('settings.sensitivity.label')}
              description={t('settings.sensitivity.description')}
              valueLabel={`${Math.round(wakeWordSensitivityDraft * 100)}%`}
              min={0}
              max={1}
              step={0.05}
              value={wakeWordSensitivityDraft}
              onChange={(event) => setWakeWordSensitivityDraft(Number(event.target.value))}
            />

            <SelectField
              label={t('settings.listeningMode.label')}
              description={t('settings.listeningMode.description')}
              options={LISTENING_MODE_OPTIONS}
              value={wakeWordEnabledDraft ? 'true' : 'false'}
              onChange={(event) => setWakeWordEnabledDraft(event.target.value === 'true')}
            />

            <SelectField
              label={t('settings.stt.label')}
              description={t('settings.stt.description')}
              options={ENABLED_OPTIONS}
              value={sttEnabledDraft ? 'true' : 'false'}
              onChange={(event) => setSttEnabledDraft(event.target.value === 'true')}
            />

            <SelectField
              label={t('settings.sttModel.label')}
              description={t('settings.sttModel.description')}
              options={STT_MODEL_OPTIONS}
              value={sttModelDraft}
              onChange={(event) => setSttModelDraft(event.target.value as SttModel)}
            />

            <TextField
              label={t('settings.language.label')}
              description={t('settings.language.description')}
              value={languageDraft}
              onChange={(event) => setLanguageDraft(event.target.value)}
              maxLength={16}
              required
            />

            <SelectField
              label={t('settings.tts.label')}
              description={t('settings.tts.description')}
              options={ENABLED_OPTIONS}
              value={ttsEnabledDraft ? 'true' : 'false'}
              onChange={(event) => setTtsEnabledDraft(event.target.value === 'true')}
            />

            <TextField
              label={t('settings.ttsVoice.label')}
              description={t('settings.ttsVoice.description')}
              value={ttsVoiceDraft}
              onChange={(event) => setTtsVoiceDraft(event.target.value)}
              maxLength={64}
              required
            />
            {recommendedVoices && (
              <Text variant="caption" className="-mt-2">
                {t('settings.ttsVoice.recommended', { voices: recommendedVoices.join(', ') })}
              </Text>
            )}
          </Card>

          <div className="flex items-center gap-3">
            <Button type="submit" loading={saveState.kind === 'saving'}>
              {t('common.save')}
            </Button>
            {saveState.kind === 'success' && (
              <Text variant="muted" role="status">
                {t('common.saved')}
              </Text>
            )}
            {saveState.kind === 'error' && (
              <Text variant="body" role="alert" className="text-red-600 dark:text-red-400">
                {t('settings.saveError')}
              </Text>
            )}
          </div>
        </form>
      )}

      <div>
        <LinkButton to="/onboarding" variant="ghost" size="sm">
          {t('settings.runSetupAgain')}
        </LinkButton>
      </div>
    </div>
  )
}
