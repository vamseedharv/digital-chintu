import { Home, Image, Mic, Music, Settings } from 'lucide-react'
import type { LucideIcon } from 'lucide-react'
import type { TranslationKey } from '../i18n/translations'

export interface NavItem {
  labelKey: TranslationKey
  path: string
  icon: LucideIcon
}

// Add a { labelKey, path, icon } here (labelKey referencing a translations.ts
// key) and a matching route in app/router.tsx when a new top-level page
// lands. Don't add placeholder entries for pages that don't exist yet.
export const navItems: NavItem[] = [
  { labelKey: 'nav.home', path: '/', icon: Home },
  { labelKey: 'nav.conversation', path: '/conversation', icon: Mic },
  { labelKey: 'nav.media', path: '/media', icon: Music },
  { labelKey: 'nav.photoFrame', path: '/photo-frame', icon: Image },
  { labelKey: 'nav.settings', path: '/settings', icon: Settings },
]
