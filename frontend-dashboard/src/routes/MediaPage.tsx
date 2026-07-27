import { Music2, Pause, Play, SkipBack, SkipForward, Square, X } from 'lucide-react'
import { Link } from 'react-router'
import { useNowPlaying } from '../api/useNowPlaying'
import { EmptyState } from '../components/ui/EmptyState'
import { Text } from '../components/ui/Text'
import { VoiceSurface } from '../components/voice/VoiceSurface'
import { useTranslation } from '../i18n/useTranslation'

const CONTROL_BUTTON_CLASSES =
  'flex h-12 w-12 items-center justify-center rounded-full transition-colors hover:opacity-80'
const CONTROL_BUTTON_STYLE = {
  border: '1px solid oklch(0.5 0.14 var(--aria-h1) / 0.5)',
  background: 'oklch(0.15 0.02 265 / 0.5)',
  color: 'var(--aria-text0)',
}

// The Media fullscreen screen — launched from the dashboard's Now
// Playing tile (components/dashboard/NowPlayingTile.tsx), showing
// whichever source src/api/useNowPlaying.ts (028_Media_Controller)
// currently reports as active, at full size: a real embedded player
// for a source that has one (YouTube), or bigger artwork plus the same
// transport controls the tile itself offers for a source that doesn't
// (Spotify plays on the user's own app/device, not in-browser).
//
// Voice integration point: "close"/"pause"/"play on Spotify instead"
// are meant to be handled by a future media-control intent (mirroring
// how 034_Search's "search for" intent is registered in
// backend/app/services/builtin_intents.py) that would call
// `navigate('/', { replace: true })` here on a "close" command. The X
// button below is the touch/manual fallback for the same action.
export function MediaPage() {
  const { t } = useTranslation()
  const { state, controls } = useNowPlaying()
  const nowPlaying = state.kind === 'success' ? state.nowPlaying : null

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

      {!nowPlaying && (
        <div className="relative z-10">
          <EmptyState
            icon={Music2}
            title={t('media.nothingPlayingTitle')}
            description={t('media.nothingPlayingDescription')}
          />
        </div>
      )}

      {nowPlaying && nowPlaying.embedUrl && (
        <div className="relative z-10 flex flex-col items-center gap-4 text-center">
          <div
            className="aspect-video w-[min(90vw,1500px)] overflow-hidden rounded-2xl"
            style={{
              border: '1px solid oklch(0.5 0.14 var(--aria-h1) / var(--aria-border-a))',
              boxShadow: '0 0 50px oklch(0.5 0.16 var(--aria-h1) / var(--aria-glow-a))',
            }}
          >
            <iframe
              className="h-full w-full"
              src={nowPlaying.embedUrl}
              title={nowPlaying.title}
              allow="autoplay; encrypted-media; picture-in-picture"
              allowFullScreen
            />
          </div>
          <Text className="text-lg font-semibold">{nowPlaying.title}</Text>
          {controls.stop && (
            <button
              type="button"
              aria-label={t('dashboard.nowPlaying.stop')}
              onClick={controls.stop}
              className={CONTROL_BUTTON_CLASSES}
              style={CONTROL_BUTTON_STYLE}
            >
              <Square className="h-5 w-5" aria-hidden="true" />
            </button>
          )}
        </div>
      )}

      {nowPlaying && !nowPlaying.embedUrl && (
        <div className="relative z-10 flex flex-col items-center gap-6 text-center">
          {nowPlaying.artworkUrl ? (
            <img
              src={nowPlaying.artworkUrl}
              alt=""
              className="h-64 w-64 rounded-2xl object-cover"
              style={{ boxShadow: '0 0 50px oklch(0.5 0.16 var(--aria-h1) / var(--aria-glow-a))' }}
            />
          ) : (
            <div
              className="flex h-64 w-64 items-center justify-center rounded-2xl"
              style={{
                border: '1px solid oklch(0.5 0.14 var(--aria-h1) / var(--aria-border-a))',
                boxShadow: '0 0 50px oklch(0.5 0.16 var(--aria-h1) / var(--aria-glow-a))',
              }}
            >
              <Music2
                className="h-16 w-16"
                style={{ color: 'var(--aria-muted0)' }}
                aria-hidden="true"
              />
            </div>
          )}
          <div>
            <Text variant="caption" className="uppercase tracking-wide">
              {nowPlaying.sourceLabel}
            </Text>
            <Text className="text-2xl font-semibold">{nowPlaying.title}</Text>
            {nowPlaying.subtitle && <Text variant="muted">{nowPlaying.subtitle}</Text>}
          </div>
          <div className="flex items-center gap-4">
            {controls.previous && (
              <button
                type="button"
                aria-label={t('dashboard.nowPlaying.previous')}
                onClick={controls.previous}
                className={CONTROL_BUTTON_CLASSES}
                style={CONTROL_BUTTON_STYLE}
              >
                <SkipBack className="h-5 w-5" aria-hidden="true" />
              </button>
            )}
            {(controls.play || controls.pause) && (
              <button
                type="button"
                aria-label={
                  nowPlaying.isPlaying
                    ? t('dashboard.nowPlaying.pause')
                    : t('dashboard.nowPlaying.play')
                }
                onClick={nowPlaying.isPlaying ? controls.pause : controls.play}
                className={CONTROL_BUTTON_CLASSES}
                style={CONTROL_BUTTON_STYLE}
              >
                {nowPlaying.isPlaying ? (
                  <Pause className="h-6 w-6" aria-hidden="true" />
                ) : (
                  <Play className="h-6 w-6" aria-hidden="true" />
                )}
              </button>
            )}
            {controls.next && (
              <button
                type="button"
                aria-label={t('dashboard.nowPlaying.next')}
                onClick={controls.next}
                className={CONTROL_BUTTON_CLASSES}
                style={CONTROL_BUTTON_STYLE}
              >
                <SkipForward className="h-5 w-5" aria-hidden="true" />
              </button>
            )}
          </div>
        </div>
      )}
    </VoiceSurface>
  )
}
