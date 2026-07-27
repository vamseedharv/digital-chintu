import { Maximize2 } from 'lucide-react'
import { Link } from 'react-router'
import { PhotoFrameSlideshow } from './PhotoFrameSlideshow'
import { useTranslation } from '../../i18n/useTranslation'

// The Home screen's on-page Photo Frame panel (40% width alongside the tile
// grid, per the source design) — gated by the `photo_frame_enabled` setting
// at the call site (routes/DashboardPage.tsx), not here. Expanding opens
// routes/PhotoFramePage.tsx, the fullscreen slideshow. The gradient
// background is a fallback surface only — PhotoFrameSlideshow (027_Photo_
// Frame) fills this panel edge-to-edge once a real photo loads; the
// gradient only shows through during loading/unavailable/empty/error
// states, or at the crossfade's own transparent moment.
export function PhotoFramePanel() {
  const { t } = useTranslation()

  return (
    <div
      className="relative hidden shrink-0 overflow-hidden rounded-3xl border lg:block lg:w-2/5"
      style={{
        borderColor: 'oklch(0.4 0.08 var(--aria-h1) / 0.3)',
        backgroundImage:
          'repeating-linear-gradient(135deg, oklch(0.22 0.02 265), oklch(0.22 0.02 265) 14px, oklch(0.17 0.02 265) 14px, oklch(0.17 0.02 265) 28px)',
        boxShadow: '0 0 40px oklch(0.5 0.14 var(--aria-h1) / calc(var(--aria-glow-a) * 0.5))',
      }}
    >
      <h2 className="sr-only">{t('dashboard.photoFrame.title')}</h2>

      <PhotoFrameSlideshow className="absolute inset-0 h-full w-full" />

      <Link
        to="/photo-frame"
        aria-label={t('dashboard.photoFrame.expand')}
        className="absolute right-3.5 top-3.5 flex h-9 w-9 items-center justify-center rounded-full backdrop-blur-md transition-colors hover:bg-white/10"
        style={{
          border: '1px solid oklch(0.5 0.14 var(--aria-h1) / 0.5)',
          background: 'oklch(0.15 0.02 265 / 0.5)',
          color: 'var(--aria-text0)',
        }}
      >
        <Maximize2 className="h-4 w-4" aria-hidden="true" />
      </Link>
    </div>
  )
}
