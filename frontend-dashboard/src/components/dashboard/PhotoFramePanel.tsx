import { Maximize2 } from 'lucide-react'
import { useNavigate } from 'react-router'
import { useTranslation } from '../../i18n/useTranslation'
import { Card } from '../ui/Card'
import { Text } from '../ui/Text'

// The reference design's large side panel — a visual match, not a real
// photo-storage/slideshow feature (027_Photo_Frame, Phase 5, hasn't
// started). The expand button opens the new /photo-frame demo route, the
// reference design's own "launched on demand from the on-page frame".
export function PhotoFramePanel() {
  const { t } = useTranslation()
  const navigate = useNavigate()

  return (
    <Card className="relative flex h-56 flex-col items-center justify-center gap-2 overflow-hidden p-6 text-center sm:col-span-2 lg:col-span-3">
      <div
        aria-hidden="true"
        className="absolute inset-0 opacity-30 [background:repeating-linear-gradient(45deg,var(--color-slate-400)_0_10px,transparent_10px_24px)] dark:opacity-20 dark:[background:repeating-linear-gradient(45deg,var(--color-slate-600)_0_10px,transparent_10px_24px)]"
      />
      <button
        type="button"
        onClick={() => navigate('/photo-frame')}
        aria-label={t('dashboard.photoFrame.expand')}
        className="glass absolute right-4 top-4 rounded-full p-2 text-slate-600 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand-500 dark:text-slate-300"
      >
        <Maximize2 className="h-4 w-4" aria-hidden="true" />
      </button>
      <p className="relative font-mono text-xs uppercase tracking-wider text-slate-500 dark:text-slate-400">
        {t('dashboard.photoFrame.caption')}
      </p>
      <Text variant="muted" className="relative">
        {t('dashboard.photoFrame.hint')}
      </Text>
      <Text
        variant="caption"
        className="relative font-medium uppercase tracking-wide text-brand-600 dark:text-brand-400"
      >
        {t('dashboard.demoPreview')}
      </Text>
    </Card>
  )
}
