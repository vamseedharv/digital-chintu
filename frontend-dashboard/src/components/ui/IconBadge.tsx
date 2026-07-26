import clsx from 'clsx'
import type { LucideIcon } from 'lucide-react'

export type IconBadgeAccent = 'violet' | 'cyan'

export interface IconBadgeProps {
  icon: LucideIcon
  accent?: IconBadgeAccent
  className?: string
}

// The glowing rounded-square icon badge used at the head of every dashboard
// tile (WidgetCard), each Settings section, and Onboarding's step icons —
// extracted here so the two accent "slots" (theme-accent-1/2, driven by the
// color-theme/glow-intensity settings — see index.css and
// theme/AppearanceProvider.tsx) have exactly one place to change, instead
// of being hand-typed per caller. The `'violet' | 'cyan'` type name is kept
// as-is (matching this app's default Aurora Violet theme) even though the
// actual rendered hue now follows whatever color theme is selected.
const ACCENT_CLASSES: Record<IconBadgeAccent, string> = {
  violet: 'theme-accent-1-border theme-accent-1-bg theme-accent-1-glow',
  cyan: 'theme-accent-2-border theme-accent-2-bg theme-accent-2-glow',
}

const ACCENT_ICON_CLASSES: Record<IconBadgeAccent, string> = {
  violet: 'theme-accent-1-text',
  cyan: 'theme-accent-2-text',
}

export function IconBadge({ icon: Icon, accent = 'violet', className }: IconBadgeProps) {
  return (
    <span
      className={clsx(
        'flex h-9 w-9 shrink-0 items-center justify-center rounded-xl border',
        ACCENT_CLASSES[accent],
        className,
      )}
    >
      <Icon aria-hidden="true" className={clsx('h-4 w-4', ACCENT_ICON_CLASSES[accent])} />
    </span>
  )
}
