import { Music2, Pause, Play, SkipBack, SkipForward, Square } from 'lucide-react'
import { Link } from 'react-router'
import { useNowPlaying } from '../../api/useNowPlaying'
import { useTranslation } from '../../i18n/useTranslation'
import { Text } from '../ui/Text'
import { WidgetCard } from './WidgetCard'

const CONTROL_BUTTON_CLASSES =
  'flex h-9 w-9 items-center justify-center rounded-full text-slate-500 transition-colors hover:text-brand-600 disabled:cursor-not-allowed disabled:opacity-40 dark:text-slate-400 dark:hover:text-brand-400'

// 028_Media_Controller's dashboard entry point — the unifying "what's
// playing right now, across whichever source is actually active"
// surface (see src/api/useNowPlaying.ts). Deliberately doesn't
// hardcode which source it's showing: it renders whatever `controls`
// the active source actually supports (Spotify offers all four
// transport controls; YouTube offers only `stop`, since this app has
// no wiring for real IFrame Player play/pause/skip control), rather
// than assuming a fixed control set. A real link into the full Media
// screen (routes/MediaPage.tsx) — swapping in a future source only
// means useNowPlaying gaining another branch, not this component
// changing shape.
export function NowPlayingTile() {
  const { t } = useTranslation()
  const { state, controls } = useNowPlaying()

  return (
    <WidgetCard icon={Music2} title={t('dashboard.nowPlaying.title')}>
      {state.kind === 'loading' && (
        <span className="sr-only" role="status">
          {t('dashboard.nowPlaying.loadingSrOnly')}
        </span>
      )}

      {state.kind === 'error' && <Text variant="muted">{t('dashboard.nowPlaying.loadError')}</Text>}

      {state.kind === 'success' && state.nowPlaying === null && (
        <>
          <Text>{t('dashboard.nowPlaying.placeholderTrack')}</Text>
          <Text variant="muted" className="mt-1">
            {t('dashboard.nowPlaying.placeholderSub')}
          </Text>
        </>
      )}

      {state.kind === 'success' && state.nowPlaying !== null && (
        <div>
          <div className="flex items-center gap-3">
            {state.nowPlaying.artworkUrl ? (
              <img
                src={state.nowPlaying.artworkUrl}
                alt=""
                className="h-12 w-12 shrink-0 rounded-md object-cover"
              />
            ) : (
              <div className="flex h-12 w-12 shrink-0 items-center justify-center rounded-md bg-slate-200 dark:bg-slate-700">
                <Music2 className="h-6 w-6 text-slate-400" aria-hidden="true" />
              </div>
            )}
            <div className="min-w-0">
              <Text variant="caption" className="uppercase tracking-wide">
                {state.nowPlaying.sourceLabel}
              </Text>
              <Text className="truncate font-semibold text-slate-900 dark:text-slate-50">
                {state.nowPlaying.title}
              </Text>
              {state.nowPlaying.subtitle && (
                <Text variant="caption" className="truncate">
                  {state.nowPlaying.subtitle}
                </Text>
              )}
            </div>
          </div>

          <div className="mt-3 flex items-center justify-center gap-2">
            {controls.previous && (
              <button
                type="button"
                aria-label={t('dashboard.nowPlaying.previous')}
                onClick={controls.previous}
                className={CONTROL_BUTTON_CLASSES}
              >
                <SkipBack className="h-5 w-5" aria-hidden="true" />
              </button>
            )}
            {(controls.play || controls.pause) && (
              <button
                type="button"
                aria-label={
                  state.nowPlaying.isPlaying
                    ? t('dashboard.nowPlaying.pause')
                    : t('dashboard.nowPlaying.play')
                }
                onClick={state.nowPlaying.isPlaying ? controls.pause : controls.play}
                className={CONTROL_BUTTON_CLASSES}
              >
                {state.nowPlaying.isPlaying ? (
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
              >
                <SkipForward className="h-5 w-5" aria-hidden="true" />
              </button>
            )}
            {controls.stop && (
              <button
                type="button"
                aria-label={t('dashboard.nowPlaying.stop')}
                onClick={controls.stop}
                className={CONTROL_BUTTON_CLASSES}
              >
                <Square className="h-5 w-5" aria-hidden="true" />
              </button>
            )}
          </div>
        </div>
      )}

      <Link
        to="/media"
        className="mt-3 inline-block text-xs font-medium uppercase tracking-wide text-brand-600 hover:underline dark:text-brand-400"
      >
        {t('dashboard.nowPlaying.open')}
      </Link>
    </WidgetCard>
  )
}
