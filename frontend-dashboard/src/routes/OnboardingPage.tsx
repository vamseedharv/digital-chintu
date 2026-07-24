import { useEffect, useState } from 'react'
import type { FormEvent } from 'react'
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

export function OnboardingPage() {
  const { t } = useTranslation()
  const { state, saveState, save } = useSettings()
  const navigate = useNavigate()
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

  function handleSubmit(event: FormEvent) {
    event.preventDefault()
    void save({ app_name: appNameDraft, default_theme: themeDraft, onboarding_complete: true })
  }

  function handleSkip() {
    void save({ onboarding_complete: true })
  }

  return (
    <div className="flex min-h-screen items-center justify-center p-6">
      <div className="w-full max-w-md space-y-6">
        <div className="text-center">
          <Heading level={1}>{t('onboarding.welcome')}</Heading>
          <Text variant="muted" className="mt-1">
            {t('onboarding.intro')}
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

          {state.kind === 'success' && (
            <form onSubmit={handleSubmit} className="space-y-4" noValidate>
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

              {saveState.kind === 'error' && (
                <Text variant="body" role="alert" className="text-red-600 dark:text-red-400">
                  {t('onboarding.saveError')}
                </Text>
              )}

              <div className="flex items-center gap-3">
                <Button type="submit" loading={saveState.kind === 'saving'}>
                  {t('onboarding.getStarted')}
                </Button>
                <Button type="button" variant="ghost" onClick={handleSkip}>
                  {t('onboarding.skip')}
                </Button>
              </div>
            </form>
          )}
        </Card>
      </div>
    </div>
  )
}
