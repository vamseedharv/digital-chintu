import type { ReactNode } from 'react'
import type { LucideIcon } from 'lucide-react'
import { Card } from '../ui/Card'
import { Heading } from '../ui/Heading'

export interface WidgetCardProps {
  icon?: LucideIcon
  title: string
  children: ReactNode
}

// Shared Card + icon + <h2> shell so a new widget only has to write its own
// content, not re-derive this layout — every widget tile (built-in or a
// future feature's) renders through this one component. The icon badge and
// corner glow read the Aria appearance variables (theme/appearance.ts) so
// every dashboard tile picks up the active color theme/glow intensity, not
// just the dedicated voice/* screens.
export function WidgetCard({ icon: Icon, title, children }: WidgetCardProps) {
  return (
    <Card className="relative flex h-full flex-col overflow-hidden">
      <div
        aria-hidden="true"
        className="pointer-events-none absolute -right-6 -top-10 h-32 w-32 rounded-full blur-2xl"
        style={{ background: 'oklch(0.5 0.16 var(--aria-h1) / calc(var(--aria-glow-a) * 0.5))' }}
      />
      <div className="relative flex flex-shrink-0 items-center gap-2.5">
        {Icon && (
          <div
            className="flex h-9 w-9 shrink-0 items-center justify-center rounded-[11px]"
            style={{
              background: 'oklch(0.28 0.07 var(--aria-h1) / 0.5)',
              boxShadow: '0 0 16px oklch(0.6 0.16 var(--aria-h1) / var(--aria-glow-a))',
              border: '1px solid oklch(0.6 0.16 var(--aria-h1) / var(--aria-glow-a))',
            }}
          >
            <Icon aria-hidden="true" className="h-4 w-4" style={{ color: 'oklch(0.95 0.02 90)' }} />
          </div>
        )}
        <Heading level={2}>{title}</Heading>
      </div>
      <div className="relative mt-3 min-h-0 flex-1 overflow-y-auto">{children}</div>
    </Card>
  )
}
