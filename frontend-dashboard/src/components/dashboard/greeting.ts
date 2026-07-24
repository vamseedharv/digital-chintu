import type { TranslationKey } from '../../i18n/translations'

export function getGreeting(date: Date): TranslationKey {
  const hour = date.getHours()

  if (hour < 5) return 'dashboard.greeting.night'
  if (hour < 12) return 'dashboard.greeting.morning'
  if (hour < 17) return 'dashboard.greeting.afternoon'
  if (hour < 21) return 'dashboard.greeting.evening'
  return 'dashboard.greeting.night'
}
