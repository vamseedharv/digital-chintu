import { useEffect, useState } from 'react'
import type { FormEvent } from 'react'
import clsx from 'clsx'
import { useNavigate } from 'react-router'
import { useSettings } from '../api/useSettings'
import type { ThemePreference } from '../api/settings'
import { Button } from '../components/ui/Button'
import { Card } from '../components/ui/Card'
import { Heading } from '../components/ui/Heading'
import { SelectField } from '../components/ui/SelectField'
import { Skeleton } from '../components/ui/Skeleton'
import { Text } from '../components/ui/Text'
import { TextField } from '../components/ui/TextField'
import { useTranslation } from '../i18n/useTranslation'

type Step = 'details' | 'wakeWord'

export function OnboardingPage() {
  const { t } = useTranslation()
  const { state, saveState, save } = useSettings()
  const navigate = useNavigate()
  const [step, setStep] = useState<Step>('details')
  const [appNameDraft, setAppNameDraft] = useState('')
  const [themeDraft, setThemeDraft] = useState<ThemePreference>('system')

  const THEME_OPTIONS: { value: ThemePreference; label: string }[] = [
    { value: 'system', label: t('common.theme.system') },
    { value: 'light', label: t('common.theme.light') },
    { value: 'dark', label: t('common.theme.dark') },
  ]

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

  // Moves to the second, decorative step — doesn't save anything yet. See
  // the wake-word step's own comment below for why it stays a demo.
  function handleDetailsSubmit(event: FormEvent) {
    event.preventDefault()
    setStep('wakeWord')
  }

  // The actual save + completion, now triggered from the wake-word step.
  function handleFinish() {
    void save({ app_name: appNameDraft, default_theme: themeDraft, onboarding_complete: true })
  }

  function handleSkip() {
    void save({ onboarding_complete: true })
  }

  return (
    <div className="flex min-h-screen items-center justify-center p-6">
      <div className="w-full max-w-md space-y-6">
        <div className="text-center">
          <Heading level={1} className="shimmer-text !text-3xl sm:!text-4xl">
            {t('onboarding.welcome')}
          </Heading>
          <Text variant="muted" className="mt-1">
            {step === 'details'
              ? t('onboarding.intro')
              : t('onboarding.wakeWordIntro', { appName: appNameDraft })}
          </Text>
        </div>

        <Card>
          {state.kind === 'loading' && (
            <div className="space-y-3" role="status">
              <span className="sr-only">{t('onboarding.loadingSrOnly')}</span>
              <Skeleton className="h-9 w-full" />
              <Skeleton className="h-9 w-full" />
            </div>
          )}

          {state.kind === 'error' && (
            <p className="text-red-600 dark:text-red-400" role="alert">
              {t('onboarding.loadError')}
            </p>
          )}

          {state.kind === 'success' && step === 'details' && (
            <form onSubmit={handleDetailsSubmit} className="space-y-4" noValidate>
              <TextField
                label={t('onboarding.nameLabel')}
                description={t('onboarding.nameDescription')}
                value={appNameDraft}
                onChange={(event) => setAppNameDraft(event.target.value)}
                maxLength={64}
                required
                autoFocus
              />

              <SelectField
                label={t('settings.theme.label')}
                description={t('onboarding.themeDescription')}
                options={THEME_OPTIONS}
                value={themeDraft}
                onChange={(event) => setThemeDraft(event.target.value as ThemePreference)}
              />

              <div className="flex items-center gap-3">
                <Button type="submit">{t('onboarding.continue')}</Button>
                <Button type="button" variant="ghost" onClick={handleSkip}>
                  {t('onboarding.skip')}
                </Button>
              </div>
            </form>
          )}

          {/* This step is a visual preview, not real wake-word training: this
              app has no browser microphone access anywhere (the assistant's
              mic is the server/device's own audio input, see
              docs/features/011_Wake_Word.md) and no per-voice enrollment
              capability exists on the backend. The "1" indicator is a
              static illustration, not a live recording counter. */}
          {state.kind === 'success' && step === 'wakeWord' && (
            <div className="space-y-6 text-center">
              <Text
                variant="caption"
                className="font-mono uppercase tracking-wider text-slate-500 dark:text-slate-400"
              >
                {t('onboarding.wakeWordStep')}
              </Text>

              <Heading level={2}>
                {t('onboarding.wakeWordPrompt', { appName: appNameDraft })}
              </Heading>

              <div className="flex items-center justify-center gap-3" aria-hidden="true">
                {[1, 2, 3].map((n) => (
                  <span
                    key={n}
                    className={clsx(
                      'flex h-12 w-12 items-center justify-center rounded-full border text-lg font-semibold',
                      n === 1
                        ? 'border-brand-500 bg-brand-500/10 text-brand-600 shadow-[0_0_20px_-4px_var(--color-brand-500)] dark:border-brand-400 dark:bg-brand-400/15 dark:text-brand-300'
                        : 'border-slate-300 text-slate-400 dark:border-slate-700 dark:text-slate-500',
                    )}
                  >
                    {n}
                  </span>
                ))}
              </div>

              <Text variant="muted">{t('onboarding.wakeWordHint')}</Text>
              <Text
                variant="caption"
                className="font-medium uppercase tracking-wide text-brand-600 dark:text-brand-400"
              >
                {t('dashboard.demoPreview')}
              </Text>

              {saveState.kind === 'error' && (
                <Text variant="body" role="alert" className="text-red-600 dark:text-red-400">
                  {t('onboarding.saveError')}
                </Text>
              )}

              <div className="flex items-center justify-center gap-3">
                <Button type="button" onClick={handleFinish} loading={saveState.kind === 'saving'}>
                  {t('onboarding.getStarted')}
                </Button>
                <Button type="button" variant="ghost" onClick={handleSkip}>
                  {t('onboarding.skip')}
                </Button>
              </div>
            </div>
          )}
        </Card>
      </div>
    </div>
  )
}
