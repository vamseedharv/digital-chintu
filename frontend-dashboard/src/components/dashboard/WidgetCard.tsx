import clsx from 'clsx'
import type { ReactNode } from 'react'
import type { LucideIcon } from 'lucide-react'
import { Card } from '../ui/Card'

export interface WidgetCardProps {
  icon?: LucideIcon
  title: string
  children: ReactNode
}

// Shared Card + icon badge + <h2> shell so a new widget only has to write
// its own content, not re-derive this layout — every widget tile (built-in
// or a future feature's) renders through this one component. The title is
// a plain <h2> (not the shared Heading component): it needs a visual
// treatment — small, uppercase, monospaced — specific to this one "eyebrow
// label" role, which shouldn't leak into Heading's level-2 default used
// elsewhere (e.g. SettingsPage's section headings). The semantic heading
// level/role is identical either way, so this doesn't change what a
// screen reader announces.
export function WidgetCard({ icon: Icon, title, children }: WidgetCardProps) {
  return (
    <Card>
      <div className="flex items-center gap-3">
        {Icon && (
          <span
            className={clsx(
              'flex h-9 w-9 shrink-0 items-center justify-center rounded-xl border',
              'border-brand-500/30 bg-brand-500/10 shadow-[0_0_16px_-4px_var(--color-brand-500)]',
              'dark:border-brand-400/40 dark:bg-brand-400/15 dark:shadow-[0_0_18px_-4px_var(--color-brand-400)]',
            )}
          >
            <Icon aria-hidden="true" className="h-4 w-4 text-brand-600 dark:text-brand-300" />
          </span>
        )}
        <h2 className="font-mono text-[11px] font-medium uppercase tracking-wider text-slate-500 dark:text-slate-400">
          {title}
        </h2>
      </div>
      <div className="mt-4">{children}</div>
    </Card>
  )
}
