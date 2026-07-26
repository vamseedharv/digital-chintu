import { X } from 'lucide-react'
import { Link } from 'react-router'
import { VoiceSurface } from '../components/voice/VoiceSurface'
import { useTranslation } from '../i18n/useTranslation'

// The Media fullscreen screen — launched on demand from the dashboard's
// Now Playing tile (components/dashboard/NowPlayingTile.tsx). No
// 028_Media_Controller backend exists yet (see CLAUDE.md), so the surface
// itself is an honest placeholder; swapping in a real player only means
// replacing the placeholder <div> below with e.g. an embedded player
// component wired to that future backend.
//
// Voice integration point: "close"/"pause"/"play on Spotify instead" are
// meant to be handled by a future media-control intent (mirroring how
// 034_Search's "search for" intent is registered in
// backend/app/services/builtin_intents.py) that would call
// `navigate('/', { replace: true })` here on a "close" command. The X
// button below is the touch/manual fallback for the same action.
export function MediaPage() {
  const { t } = useTranslation()

  return (
    <VoiceSurface className="items-center justify-center p-6">
      <h1 className="sr-only">{t('media.title')}</h1>
      <Link
        to="/"
        aria-label={t('media.backToDashboard')}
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
          className="flex aspect-video w-[min(90vw,1100px)] items-center justify-center rounded-2xl"
          style={{
            backgroundImage:
              'repeating-linear-gradient(135deg, oklch(0.22 0.02 265), oklch(0.22 0.02 265) 12px, oklch(0.17 0.02 265) 12px, oklch(0.17 0.02 265) 24px)',
            border: '1px solid oklch(0.5 0.14 var(--aria-h1) / var(--aria-border-a))',
            boxShadow: '0 0 50px oklch(0.5 0.16 var(--aria-h1) / var(--aria-glow-a))',
          }}
        >
          <span
            className="font-[family-name:var(--font-mono-aria)] text-sm"
            style={{ color: 'oklch(0.65 0.03 var(--aria-h1))' }}
          >
            {t('media.placeholder')}
          </span>
        </div>
        <p style={{ color: 'var(--aria-muted0)' }}>{t('media.voiceHints')}</p>
        <p
          className="font-[family-name:var(--font-mono-aria)] text-xs"
          style={{ color: 'oklch(0.5 0.03 var(--aria-h1))' }}
        >
          {t('media.launchedFrom')}
        </p>
      </div>
    </VoiceSurface>
  )
}
