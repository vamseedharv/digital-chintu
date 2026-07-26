import { useEffect, useState } from 'react'
import type { FormEvent } from 'react'
import { useNavigate } from 'react-router'
import { useSettings } from '../api/useSettings'
import type { ThemePreference } from '../api/settings'
import { AriaButton } from '../components/voice/AriaButton'
import { AriaSelectField } from '../components/voice/AriaSelectField'
import { AriaTextField } from '../components/voice/AriaTextField'
import { OrbVisualizer } from '../components/voice/OrbVisualizer'
import { VoiceSurface } from '../components/voice/VoiceSurface'
import { Skeleton } from '../components/ui/Skeleton'
import { Text } from '../components/ui/Text'
import { useTranslation } from '../i18n/useTranslation'
import {
  COLOR_THEMES,
  GLOW_INTENSITIES,
  MOTION_ENERGIES,
  type ColorTheme,
  type GlowIntensity,
  type MotionEnergy,
} from '../theme/appearance'
import {
  COLOR_THEME_LABEL_KEY,
  GLOW_INTENSITY_LABEL_KEY,
  MOTION_ENERGY_LABEL_KEY,
} from '../theme/appearanceLabels'
import { useAppearance } from '../theme/useAppearance'

const WAKE_WORD_DETECTIONS_NEEDED = 3

// Ported from the source design's own "ONBOARDING" screen (its wake-word
// step): centered column, gap-32, text-center, on the plain VoiceSurface —
// no boxed form card. The design depicts only that one step; steps 1
// (name) and 3 (appearance) are this app's own real requirements, styled
// with the exact same step-label/heading/hint rhythm so the whole flow
// reads as one design language.
export function OnboardingPage() {
  const { t } = useTranslation()
  const { state, saveState, save } = useSettings()
  const appearance = useAppearance()
  const navigate = useNavigate()
  const [step, setStep] = useState(1)
  const [appNameDraft, setAppNameDraft] = useState('')
  const [themeDraft, setThemeDraft] = useState<ThemePreference>('system')
  const [detections, setDetections] = useState(0)

  const THEME_OPTIONS: { value: ThemePreference; label: string }[] = [
    { value: 'system', label: t('common.theme.system') },
    { value: 'light', label: t('common.theme.light') },
    { value: 'dark', label: t('common.theme.dark') },
  ]

  const COLOR_THEME_OPTIONS = COLOR_THEMES.map((value) => ({
    value,
    label: t(COLOR_THEME_LABEL_KEY[value]),
  }))
  const GLOW_OPTIONS = GLOW_INTENSITIES.map((value) => ({
    value,
    label: t(GLOW_INTENSITY_LABEL_KEY[value]),
  }))
  const MOTION_OPTIONS = MOTION_ENERGIES.map((value) => ({
    value,
    label: t(MOTION_ENERGY_LABEL_KEY[value]),
  }))

  useEffect(() => {
    if (state.kind === 'success') {
      setAppNameDraft(state.data.app_name)
      setThemeDraft(state.data.default_theme)
    }
  }, [state])

  useEffect(() => {
    if (saveState.kind === 'success') {
      navigate('/', { replace: true })
    }
  }, [saveState, navigate])

  function handleFinish(event: FormEvent) {
    event.preventDefault()
    void save({ app_name: appNameDraft, default_theme: themeDraft, onboarding_complete: true })
  }

  function handleSkip() {
    void save({ onboarding_complete: true })
  }

  // Demo stand-in for real wake-word enrollment — see
  // backend/app/core/voice/ and docs/features/011_Wake_Word.md. A real
  // implementation would listen for WAKE_WORD_DETECTIONS_NEEDED matches on
  // the transcription_events bus (012_Speech_To_Text) instead of a button.
  function handleSimulateDetection() {
    setDetections((current) => Math.min(current + 1, WAKE_WORD_DETECTIONS_NEEDED))
  }

  const stepLabelKey =
    step === 1
      ? 'onboarding.name.stepLabel'
      : step === 2
        ? 'onboarding.wakeWord.stepLabel'
        : 'onboarding.appearance.stepLabel'

  return (
    <VoiceSurface>
      <h1 className="sr-only">{t('onboarding.title')}</h1>
      <div className="relative z-10 flex flex-1 flex-col items-center justify-center gap-8 px-10 py-10 text-center">
        {state.kind === 'loading' && (
          <div className="w-full max-w-sm space-y-3" role="status">
            <span className="sr-only">{t('onboarding.loadingSrOnly')}</span>
            <Skeleton className="h-9 w-full" />
            <Skeleton className="h-9 w-full" />
          </div>
        )}

        {state.kind === 'error' && (
          <p className="text-red-400" role="alert">
            {t('onboarding.loadError')}
          </p>
        )}

        {state.kind === 'success' && (
          <>
            <div
              className="font-[family-name:var(--font-mono-aria)] text-xs uppercase tracking-[0.1em]"
              style={{ color: 'oklch(0.6 0.04 var(--aria-h1))' }}
            >
              {t(stepLabelKey)}
            </div>

            {step === 1 && (
              <form
                onSubmit={(event) => {
                  event.preventDefault()
                  setStep(2)
                }}
                className="flex w-full max-w-sm flex-col items-center gap-6"
              >
                <h2 className="max-w-[600px] text-[34px] font-bold tracking-[-0.01em]">
                  {t('onboarding.nameLabel')}
                </h2>
                <AriaTextField
                  label={t('onboarding.nameLabel')}
                  description={t('onboarding.nameDescription')}
                  value={appNameDraft}
                  onChange={(event) => setAppNameDraft(event.target.value)}
                  maxLength={64}
                  required
                  autoFocus
                />
                <div className="flex items-center gap-3">
                  <AriaButton type="submit" disabled={!appNameDraft.trim()}>
                    {t('onboarding.continue')}
                  </AriaButton>
                  <AriaButton type="button" variant="ghost" onClick={handleSkip}>
                    {t('onboarding.skip')}
                  </AriaButton>
                </div>
              </form>
            )}

            {step === 2 && (
              <>
                <h2 className="max-w-[600px] text-[34px] font-bold tracking-[-0.01em]">
                  {t('onboarding.wakeWord.instruction', { wakeWord: `Hey ${appNameDraft}` })}
                </h2>
                <OrbVisualizer size="sm" />
                <div className="flex gap-[18px]" role="status" aria-live="polite">
                  {Array.from({ length: WAKE_WORD_DETECTIONS_NEEDED }, (_, index) => (
                    <div
                      key={index}
                      aria-hidden="true"
                      className="flex h-[66px] w-[66px] items-center justify-center rounded-full border-2 text-[22px] font-bold"
                      style={
                        index < detections
                          ? {
                              background: 'oklch(0.35 0.12 var(--aria-h1) / 0.5)',
                              borderColor: 'oklch(0.65 0.18 var(--aria-h1))',
                              boxShadow: '0 0 20px oklch(0.6 0.18 var(--aria-h1) / var(--aria-glow-a))',
                            }
                          : { borderColor: 'oklch(0.4 0.05 260 / 0.4)' }
                      }
                    >
                      {index + 1}
                    </div>
                  ))}
                  <span className="sr-only">
                    {t('onboarding.wakeWord.detected', { count: detections })}
                  </span>
                </div>
                <Text style={{ color: 'var(--aria-muted0)' }} className="text-[15px]">
                  {t('onboarding.wakeWord.hint')}
                </Text>
                <AriaButton type="button" variant="ghost" onClick={handleSimulateDetection}>
                  {t('onboarding.wakeWord.simulate')}
                </AriaButton>
                <div className="flex items-center gap-3">
                  <AriaButton type="button" variant="ghost" onClick={() => setStep(1)}>
                    {t('onboarding.back')}
                  </AriaButton>
                  <AriaButton type="button" onClick={() => setStep(3)}>
                    {t('onboarding.continue')}
                  </AriaButton>
                  <AriaButton type="button" variant="ghost" onClick={handleSkip}>
                    {t('onboarding.skip')}
                  </AriaButton>
                </div>
              </>
            )}

            {step === 3 && (
              <form onSubmit={handleFinish} className="flex w-full max-w-sm flex-col gap-5">
                <h2 className="text-[34px] font-bold tracking-[-0.01em]">
                  {t('onboarding.appearance.heading')}
                </h2>
                <Text style={{ color: 'var(--aria-muted0)' }}>{t('onboarding.appearance.intro')}</Text>

                <AriaSelectField
                  label={t('settings.theme.label')}
                  options={THEME_OPTIONS}
                  value={themeDraft}
                  onChange={(event) => setThemeDraft(event.target.value as ThemePreference)}
                />
                <AriaSelectField
                  label={t('settings.colorTheme.label')}
                  options={COLOR_THEME_OPTIONS}
                  value={appearance.colorTheme}
                  onChange={(event) => appearance.setColorTheme(event.target.value as ColorTheme)}
                />
                <AriaSelectField
                  label={t('settings.glowIntensity.label')}
                  options={GLOW_OPTIONS}
                  value={appearance.glowIntensity}
                  onChange={(event) =>
                    appearance.setGlowIntensity(event.target.value as GlowIntensity)
                  }
                />
                <AriaSelectField
                  label={t('settings.motionEnergy.label')}
                  options={MOTION_OPTIONS}
                  value={appearance.motionEnergy}
                  onChange={(event) =>
                    appearance.setMotionEnergy(event.target.value as MotionEnergy)
                  }
                />

                {saveState.kind === 'error' && (
                  <Text role="alert" className="text-red-400">
                    {t('onboarding.saveError')}
                  </Text>
                )}

                <div className="flex items-center justify-center gap-3">
                  <AriaButton type="button" variant="ghost" onClick={() => setStep(2)}>
                    {t('onboarding.back')}
                  </AriaButton>
                  <AriaButton type="submit" loading={saveState.kind === 'saving'}>
                    {t('onboarding.getStarted')}
                  </AriaButton>
                  <AriaButton type="button" variant="ghost" onClick={handleSkip}>
                    {t('onboarding.skip')}
                  </AriaButton>
                </div>
              </form>
            )}
          </>
        )}
      </div>
    </VoiceSurface>
  )
}
