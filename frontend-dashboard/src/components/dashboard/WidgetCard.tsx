import clsx from 'clsx'
import type { ReactNode } from 'react'
import type { LucideIcon } from 'lucide-react'
import { Card } from '../ui/Card'
import { IconBadge } from '../ui/IconBadge'
import type { IconBadgeAccent } from '../ui/IconBadge'
import { useTranslation } from '../../i18n/useTranslation'

export interface WidgetCardProps {
  icon?: LucideIcon
  title: string
  /** Which of the two accent hues this tile's icon glow + corner blob use —
   * callers alternate this per tile (see DashboardPage.tsx) for the
   * reference design's two-hue tile grid, rather than deriving it
   * automatically from position. */
  accent?: IconBadgeAccent
  /** Marks illustrative-only content (no real backend behind it yet) — a
   * small corner tag under the category label, not a full extra line of
   * body text. Keeps the honesty signal (see WeatherWidget.tsx's own
   * comment on why it exists at all) without making these tiles taller/
   * denser than the reference design's clean 2-line tiles. */
  demo?: boolean
  children: ReactNode
}

const BLOB_CLASSES: Record<IconBadgeAccent, string> = {
  violet: 'theme-accent-1-bg',
  cyan: 'theme-accent-2-bg',
}

// Shared Card + icon badge + <h2> shell so a new widget only has to write
// its own content, not re-derive this layout — every widget tile (built-in
// or a future feature's) renders through this one component. The title is
// a plain <h2> (not the shared Heading component): it needs a visual
// treatment — small, uppercase, monospaced — specific to this one "eyebrow
// label"/tag role, which shouldn't leak into Heading's level-2 default used
// elsewhere (e.g. SettingsPage's section headings). The semantic heading
// level/role is identical either way, so this doesn't change what a
// screen reader announces.
export function WidgetCard({ icon: Icon, title, accent = 'violet', demo, children }: WidgetCardProps) {
  const { t } = useTranslation()

  return (
    <Card className="glass-tile relative overflow-hidden">
      {/* Decorative corner glow blob, matching the reference design's
          per-tile accent — purely visual, sits behind the content. */}
      <div
        aria-hidden="true"
        className={clsx(
          'pointer-events-none absolute -right-8 -top-10 h-32 w-32 rounded-full blur-2xl',
          BLOB_CLASSES[accent],
        )}
      />
      <div className="relative flex items-start justify-between gap-3">
        {Icon ? <IconBadge icon={Icon} accent={accent} /> : <span />}
        <div className="flex flex-col items-end gap-0.5">
          <h2 className="font-mono text-[11px] font-medium uppercase tracking-wider text-slate-500 dark:text-slate-400">
            {title}
          </h2>
          {demo && (
            <span className="font-mono text-[9px] font-medium uppercase tracking-wider text-brand-600/80 dark:text-brand-400/80">
              {t('dashboard.demoPreview')}
            </span>
          )}
        </div>
      </div>
      <div className="relative mt-4">{children}</div>
    </Card>
  )
}
