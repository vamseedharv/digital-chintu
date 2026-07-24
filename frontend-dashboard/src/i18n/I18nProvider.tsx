import { useMemo } from 'react'
import type { ReactNode } from 'react'
import { useSettings } from '../api/useSettings'
import { I18nContext, translate } from './I18nContext'
import type { Vars } from './I18nContext'
import { resolveLocale } from './translations'
import type { TranslationKey } from './translations'

export function I18nProvider({ children }: { children: ReactNode }) {
  const { state } = useSettings()
  const locale = resolveLocale(state.kind === 'success' ? state.data.default_language : undefined)

  const value = useMemo(
    () => ({
      locale,
      t: (key: TranslationKey, vars?: Vars) => translate(locale, key, vars),
    }),
    [locale],
  )

  return <I18nContext.Provider value={value}>{children}</I18nContext.Provider>
}
