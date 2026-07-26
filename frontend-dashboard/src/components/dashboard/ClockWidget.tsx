import { useEffect, useState } from 'react'
import { useTranslation } from '../../i18n/useTranslation'
import { INTL_TAG } from '../../i18n/translations'

const REFRESH_INTERVAL_MS = 1_000

// The reference design's hero: a big shimmering clock, not a grid tile —
// this is DashboardPage's headline element (paired there with
// GreetingWidget's personalized line and AssistantStatusPill), not a
// WidgetCard, so it carries no icon/tag chrome of its own.
export function ClockWidget() {
  const [now, setNow] = useState(() => new Date())
  const { locale } = useTranslation()

  useEffect(() => {
    const id = setInterval(() => setNow(new Date()), REFRESH_INTERVAL_MS)
    return () => clearInterval(id)
  }, [])

  const intlTag = INTL_TAG[locale]

  return (
    // Time + date sit inline on one line, matching the reference design's
    // own "09:41 WED, JUL 25" hero — not stacked on separate lines.
    <p className="flex flex-wrap items-baseline gap-x-3">
      {/* Not an aria-live region on purpose — a ticking clock announcing
          itself every second would be noise for screen reader users; the
          time is available on request, same as any other static text. */}
      <span className="shimmer-text text-4xl font-semibold tabular-nums sm:text-5xl">
        {now.toLocaleTimeString(intlTag, { hour: '2-digit', minute: '2-digit', second: '2-digit' })}
      </span>
      <span className="font-mono text-xs uppercase tracking-wider text-slate-500 dark:text-slate-400">
        {now.toLocaleDateString(intlTag, {
          weekday: 'long',
          year: 'numeric',
          month: 'long',
          day: 'numeric',
        })}
      </span>
    </p>
  )
}
