import { useEffect, useState } from 'react'
import { INTL_TAG } from '../../i18n/translations'
import { useTranslation } from '../../i18n/useTranslation'

const REFRESH_INTERVAL_MS = 1_000

// The Home screen's header clock — a big 24-hour time with a shimmering
// gradient fill plus a short uppercase date, ported from the source
// design's header exactly (`09:41 WED, JUL 25`, `animation:shimmer`).
// Replaces this app's earlier separate "Clock" grid tile and greeting
// text, neither of which the design has — the live time here already
// serves that purpose.
export function ShimmerClock() {
  const [now, setNow] = useState(() => new Date())
  const { locale } = useTranslation()

  useEffect(() => {
    const id = setInterval(() => setNow(new Date()), REFRESH_INTERVAL_MS)
    return () => clearInterval(id)
  }, [])

  const intlTag = INTL_TAG[locale]
  const time = now.toLocaleTimeString(intlTag, { hour: '2-digit', minute: '2-digit', hour12: false })
  const date = now.toLocaleDateString(intlTag, { weekday: 'short', month: 'short', day: 'numeric' })

  return (
    <div
      className="whitespace-nowrap text-[34px] font-bold tracking-[-0.02em]"
      style={{
        background:
          'linear-gradient(120deg, oklch(0.97 0.01 90), oklch(0.75 0.08 var(--aria-h1)), oklch(0.97 0.01 90))',
        backgroundSize: '200% auto',
        WebkitBackgroundClip: 'text',
        backgroundClip: 'text',
        color: 'transparent',
        animation: 'aria-shimmer calc(6s * var(--aria-motion)) linear infinite',
      }}
    >
      {time}{' '}
      <span
        className="font-[family-name:var(--font-mono-aria)] text-sm font-medium tracking-[0.04em]"
        style={{ WebkitTextFillColor: 'oklch(0.6 0.03 260)' }}
      >
        {date.toUpperCase()}
      </span>
    </div>
  )
}
