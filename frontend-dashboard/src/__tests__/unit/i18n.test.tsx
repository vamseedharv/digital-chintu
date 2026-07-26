import { render, renderHook, screen, waitFor } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { I18nProvider } from '../../i18n/I18nProvider'
import { useTranslation } from '../../i18n/useTranslation'
import { resolveLocale } from '../../i18n/translations'

describe('resolveLocale', () => {
  it('extracts the primary subtag and matches a supported locale', () => {
    expect(resolveLocale('es-ES')).toBe('es')
    expect(resolveLocale('en-US')).toBe('en')
  })

  it('is case-insensitive', () => {
    expect(resolveLocale('ES-es')).toBe('es')
  })

  it('falls back to English for an unsupported language', () => {
    expect(resolveLocale('hi-IN')).toBe('en')
    expect(resolveLocale('fr')).toBe('en')
  })

  it('falls back to English when no tag is available yet (loading/error)', () => {
    expect(resolveLocale(undefined)).toBe('en')
  })
})

describe('useTranslation outside any I18nProvider', () => {
  it('defaults to English rather than throwing', () => {
    const { result } = renderHook(() => useTranslation())

    expect(result.current.locale).toBe('en')
    expect(result.current.t('common.save')).toBe('Save')
  })

  it('interpolates variables into the English dictionary', () => {
    const { result } = renderHook(() => useTranslation())

    expect(result.current.t('settings.ttsVoice.recommended', { voices: 'en_US-amy-medium' })).toBe(
      'Recommended for this language: en_US-amy-medium.',
    )
  })

  it('leaves an unmatched placeholder untouched rather than crashing', () => {
    const { result } = renderHook(() => useTranslation())

    expect(result.current.t('settings.ttsVoice.recommended', {})).toBe(
      'Recommended for this language: {{voices}}.',
    )
  })
})

describe('I18nProvider', () => {
  afterEach(() => {
    vi.unstubAllGlobals()
  })

  function stubSettingsFetch(defaultLanguage: string) {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue({
        ok: true,
        json: async () => ({
          app_name: 'Chintu',
          default_theme: 'system',
          onboarding_complete: true,
          default_language: defaultLanguage,
        }),
      }),
    )
  }

  function Probe() {
    const { locale, t } = useTranslation()
    return (
      <div>
        <span data-testid="locale">{locale}</span>
        <span data-testid="save-label">{t('common.save')}</span>
      </div>
    )
  }

  it('starts in English before settings load', () => {
    stubSettingsFetch('es-ES')

    render(
      <I18nProvider>
        <Probe />
      </I18nProvider>,
    )

    expect(screen.getByTestId('locale')).toHaveTextContent('en')
  })

  it('switches to the fetched default_language once settings resolve', async () => {
    stubSettingsFetch('es-ES')

    render(
      <I18nProvider>
        <Probe />
      </I18nProvider>,
    )

    await waitFor(() => {
      expect(screen.getByTestId('locale')).toHaveTextContent('es')
    })
    expect(screen.getByTestId('save-label')).toHaveTextContent('Guardar')
  })

  it('falls back to English for a language this dashboard has no translations for', async () => {
    stubSettingsFetch('hi-IN')

    render(
      <I18nProvider>
        <Probe />
      </I18nProvider>,
    )

    // Give the fetch a chance to resolve — locale should still be 'en'
    // afterward, not crash or hang on an unsupported language.
    await waitFor(() => {
      expect(screen.getByTestId('save-label')).toBeInTheDocument()
    })
    expect(screen.getByTestId('locale')).toHaveTextContent('en')
  })
})
