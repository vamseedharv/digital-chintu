import { createContext } from 'react'
import { DEFAULT_LOCALE, dictionaries } from './translations'
import type { Locale, TranslationKey } from './translations'

export type Vars = Record<string, string | number>

export interface I18nContextValue {
  locale: Locale
  t: (key: TranslationKey, vars?: Vars) => string
}

function interpolate(template: string, vars?: Vars): string {
  if (!vars) return template
  return template.replace(/{{\s*(\w+)\s*}}/g, (match, name: string) =>
    name in vars ? String(vars[name]) : match,
  )
}

function translate(locale: Locale, key: TranslationKey, vars?: Vars): string {
  return interpolate(dictionaries[locale][key], vars)
}

// A real default value (not `undefined`) — unlike ThemeContext, which
// throws outside its provider (missing theme wiring is a genuine app bug),
// missing i18n wiring should just mean "English", a safe and correct
// fallback for isolated component tests and any usage above `I18nProvider`
// in the tree. Only tests exercising a non-English locale need to provide
// their own context value.
export const I18nContext = createContext<I18nContextValue>({
  locale: DEFAULT_LOCALE,
  t: (key, vars) => translate(DEFAULT_LOCALE, key, vars),
})

export { translate }
