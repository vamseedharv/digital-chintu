import { ImageOff, X } from 'lucide-react'
import { Link } from 'react-router'
import { useSettings } from '../api/useSettings'
import { VoiceSurface } from '../components/voice/VoiceSurface'
import { EmptyState } from '../components/ui/EmptyState'
import { LinkButton } from '../components/ui/LinkButton'
import { Skeleton } from '../components/ui/Skeleton'
import { useTranslation } from '../i18n/useTranslation'

// The Photo Frame fullscreen screen — launched from the dashboard's on-page
// panel (components/dashboard/PhotoFramePanel.tsx). Respects the same
// `photo_frame_enabled` setting the panel is gated by: reaching this URL
// directly while the feature is off (e.g. a stale bookmark, or a voice
// command issued after disabling it) shows an explanatory EmptyState
// instead of a slideshow, rather than silently ignoring the setting. No
// 027_Photo_Frame backend exists yet (see CLAUDE.md), so the slideshow
// itself is an honest placeholder — see MediaPage.tsx for the same pattern.
export function PhotoFramePage() {
  const { t } = useTranslation()
  const { state } = useSettings()

  if (state.kind === 'loading') {
    return (
      <VoiceSurface className="items-center justify-center p-6">
        <Skeleton className="relative z-10 h-10 w-64" />
      </VoiceSurface>
    )
  }

  const enabled = state.kind === 'success' ? state.data.photo_frame_enabled : true

  if (!enabled) {
    return (
      <VoiceSurface className="items-center justify-center p-6">
        <div className="relative z-10">
          <EmptyState
            icon={ImageOff}
            title={t('photoFrame.disabledTitle')}
            description={t('photoFrame.disabledDescription')}
            action={<LinkButton to="/settings">{t('photoFrame.backToSettings')}</LinkButton>}
          />
        </div>
      </VoiceSurface>
    )
  }

  return (
    <VoiceSurface className="items-center justify-center p-6">
      <h1 className="sr-only">{t('photoFrame.title')}</h1>
      <Link
        to="/"
        aria-label={t('photoFrame.backToDashboard')}
        className="absolute right-5 top-5 z-20 flex h-10 w-10 items-center justify-center rounded-full backdrop-blur-md transition-colors hover:bg-white/10"
        style={{
          border: '1px solid oklch(0.5 0.14 var(--aria-h1) / 0.5)',
          background: 'oklch(0.15 0.02 265 / 0.5)',
          color: 'var(--aria-text0)',
        }}
      >
        <X className="h-5 w-5" aria-hidden="true" />
      </Link>

      <div className="relative z-10 flex flex-col items-center gap-6 text-center">
        <div
          className="flex aspect-video w-[min(90vw,1500px)] items-center justify-center rounded-[20px]"
          style={{
            backgroundImage:
              'repeating-linear-gradient(135deg, oklch(0.22 0.02 265), oklch(0.22 0.02 265) 16px, oklch(0.17 0.02 265) 16px, oklch(0.17 0.02 265) 32px)',
            border: '1px solid oklch(0.5 0.14 var(--aria-h1) / var(--aria-border-a))',
            boxShadow: '0 0 60px oklch(0.5 0.16 var(--aria-h1) / var(--aria-glow-a))',
          }}
        >
          <span
            className="font-[family-name:var(--font-mono-aria)] text-sm"
            style={{ color: 'oklch(0.65 0.03 var(--aria-h1))' }}
          >
            {t('photoFrame.placeholder')}
          </span>
        </div>
        <p style={{ color: 'var(--aria-muted0)' }}>{t('photoFrame.voiceHints')}</p>
        <p
          className="font-[family-name:var(--font-mono-aria)] text-xs"
          style={{ color: 'oklch(0.5 0.03 var(--aria-h1))' }}
        >
          {t('photoFrame.launchedFrom')}
        </p>
      </div>
    </VoiceSurface>
  )
}
