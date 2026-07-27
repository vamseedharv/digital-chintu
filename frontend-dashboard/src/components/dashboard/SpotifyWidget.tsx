import { Disc3, Pause, Play, SkipBack, SkipForward } from 'lucide-react'
import {
  nextSpotifyTrack,
  pauseSpotify,
  playSpotify,
  previousSpotifyTrack,
} from '../../api/spotify'
import { useSpotifyPlayback } from '../../api/useSpotify'
import { useTranslation } from '../../i18n/useTranslation'
import { Text } from '../ui/Text'
import { WidgetCard } from './WidgetCard'

const CONTROL_BUTTON_CLASSES =
  'flex h-9 w-9 items-center justify-center rounded-full text-slate-500 transition-colors hover:text-brand-600 disabled:cursor-not-allowed disabled:opacity-40 dark:text-slate-400 dark:hover:text-brand-400'

// 025_Spotify's dashboard entry point — playback status plus play/pause/
// skip controls for a user's own, optionally-connected Spotify account.
// Deliberately not the same tile as NowPlayingTile (a 028_Media_Controller
// placeholder, out of this feature's scope — see that component's own
// docstring); this is its own tile, real end-to-end, no backend needed
// beyond what 025_Spotify ships. `refetch` re-polls status right after a
// control command resolves — this app otherwise never polls on an
// interval (see useWeather.ts's own "fetch on mount only" precedent),
// but a play/pause toggle needs to reflect its own result somehow.
export function SpotifyWidget() {
  const { t } = useTranslation()
  const { playbackState, refetch } = useSpotifyPlayback()

  async function runCommand(command: () => Promise<void>) {
    try {
      await command()
    } finally {
      // Refetch regardless of success/failure — a failure (e.g. no
      // active device) surfaces through the next fetch's own 503
      // handling, the same fail-soft path every other widget uses.
      refetch()
    }
  }

  return (
    <WidgetCard icon={Disc3} title={t('dashboard.spotify.title')}>
      {playbackState.kind === 'unavailable' && (
        <Text variant="muted">{t('dashboard.spotify.unavailable')}</Text>
      )}

      {playbackState.kind === 'error' && (
        <Text variant="muted">{t('dashboard.spotify.loadError')}</Text>
      )}

      {playbackState.kind === 'success' && playbackState.data === null && (
        <Text variant="muted">{t('dashboard.spotify.nothingPlaying')}</Text>
      )}

      {playbackState.kind === 'success' && playbackState.data !== null && (
        <div>
          <div className="flex items-center gap-3">
            {playbackState.data.album_art_url ? (
              <img
                src={playbackState.data.album_art_url}
                alt=""
                className="h-12 w-12 shrink-0 rounded-md object-cover"
              />
            ) : (
              <div className="flex h-12 w-12 shrink-0 items-center justify-center rounded-md bg-slate-200 dark:bg-slate-700">
                <Disc3 className="h-6 w-6 text-slate-400" aria-hidden="true" />
              </div>
            )}
            <div className="min-w-0">
              <Text className="truncate font-semibold text-slate-900 dark:text-slate-50">
                {playbackState.data.track_name ?? t('dashboard.spotify.unknownTrack')}
              </Text>
              <Text variant="caption" className="truncate">
                {playbackState.data.artist_name ?? ''}
              </Text>
            </div>
          </div>

          <div className="mt-3 flex items-center justify-center gap-2">
            <button
              type="button"
              aria-label={t('dashboard.spotify.previous')}
              onClick={() => void runCommand(previousSpotifyTrack)}
              className={CONTROL_BUTTON_CLASSES}
            >
              <SkipBack className="h-5 w-5" aria-hidden="true" />
            </button>
            <button
              type="button"
              aria-label={
                playbackState.data.is_playing
                  ? t('dashboard.spotify.pause')
                  : t('dashboard.spotify.play')
              }
              onClick={() =>
                void runCommand(playbackState.data?.is_playing ? pauseSpotify : playSpotify)
              }
              className={CONTROL_BUTTON_CLASSES}
            >
              {playbackState.data.is_playing ? (
                <Pause className="h-6 w-6" aria-hidden="true" />
              ) : (
                <Play className="h-6 w-6" aria-hidden="true" />
              )}
            </button>
            <button
              type="button"
              aria-label={t('dashboard.spotify.next')}
              onClick={() => void runCommand(nextSpotifyTrack)}
              className={CONTROL_BUTTON_CLASSES}
            >
              <SkipForward className="h-5 w-5" aria-hidden="true" />
            </button>
          </div>
        </div>
      )}
    </WidgetCard>
  )
}
