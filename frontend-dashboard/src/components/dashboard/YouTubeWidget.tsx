import { useState } from 'react'
import type { FormEvent } from 'react'
import { Video, X } from 'lucide-react'
import type { VideoResultItem } from '../../api/youtube'
import { useYouTube } from '../../api/useYouTube'
import { useTranslation } from '../../i18n/useTranslation'
import { useMediaControllerContext } from '../../media/useMediaControllerContext'
import { Button } from '../ui/Button'
import { Text } from '../ui/Text'
import { WidgetCard } from './WidgetCard'

// 026_YouTube's dashboard entry point — search via the backend's
// YouTube Data API v3-backed endpoint, playback via the official
// YouTube IFrame Player API embedded directly in this tile. The player
// needs no backend credential of any kind (see docs/features/
// 026_YouTube.md's "Provider decision"). "Selected" video state lives in
// MediaControllerContext (028_Media_Controller), not local state —
// there's no backend now-playing truth for YouTube at all, so this
// shared context is the *only* place NowPlayingTile/MediaPage can learn
// "a video is currently loaded here"; see that context's own docstring.
// Deliberately its own tile, not a repurposing of NowPlayingTile.
export function YouTubeWidget() {
  const { t } = useTranslation()
  const { status, queryState, runSearch } = useYouTube()
  const { youtubeNowPlaying, setYoutubeNowPlaying } = useMediaControllerContext()
  const [query, setQuery] = useState('')

  const knownUnavailable = status.kind === 'success' && !status.data.available

  const handleSubmit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    const trimmed = query.trim()
    if (trimmed) void runSearch(trimmed)
  }

  function selectVideo(result: VideoResultItem) {
    setYoutubeNowPlaying({
      videoId: result.video_id,
      title: result.title,
      thumbnailUrl: result.thumbnail_url || null,
    })
  }

  if (youtubeNowPlaying) {
    return (
      <WidgetCard icon={Video} title={t('dashboard.youtube.title')}>
        <div className="flex items-center justify-between gap-2">
          <Text className="min-w-0 truncate font-medium">{youtubeNowPlaying.title}</Text>
          <button
            type="button"
            aria-label={t('dashboard.youtube.backToResults')}
            onClick={() => setYoutubeNowPlaying(null)}
            className="shrink-0 text-slate-400 hover:text-brand-600 dark:hover:text-brand-400"
          >
            <X className="h-4 w-4" aria-hidden="true" />
          </button>
        </div>
        <div className="mt-2 aspect-video w-full overflow-hidden rounded-lg">
          <iframe
            className="h-full w-full"
            src={`https://www.youtube.com/embed/${youtubeNowPlaying.videoId}?autoplay=1`}
            title={youtubeNowPlaying.title}
            allow="autoplay; encrypted-media; picture-in-picture"
            allowFullScreen
          />
        </div>
      </WidgetCard>
    )
  }

  return (
    <WidgetCard icon={Video} title={t('dashboard.youtube.title')}>
      <form onSubmit={handleSubmit} className="flex gap-2">
        <label htmlFor="dashboard-youtube-input" className="sr-only">
          {t('dashboard.youtube.title')}
        </label>
        <input
          id="dashboard-youtube-input"
          type="text"
          value={query}
          onChange={(event) => setQuery(event.target.value)}
          placeholder={t('dashboard.youtube.placeholder')}
          className="w-full min-w-0 flex-1 rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 shadow-sm transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand-500 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-50"
        />
        <Button
          type="submit"
          loading={queryState.kind === 'searching'}
          disabled={!query.trim() || knownUnavailable}
        >
          <span className="sr-only sm:not-sr-only">{t('dashboard.youtube.submit')}</span>
        </Button>
      </form>

      <div className="mt-3">
        {queryState.kind === 'searching' && (
          <span className="sr-only" role="status">
            {t('dashboard.youtube.loadingSrOnly')}
          </span>
        )}

        {queryState.kind === 'idle' && knownUnavailable && (
          <Text variant="muted" role="alert">
            {t('dashboard.youtube.unavailable')}
          </Text>
        )}

        {queryState.kind === 'unavailable' && (
          <Text variant="muted" role="alert">
            {t('dashboard.youtube.unavailable')}
          </Text>
        )}

        {queryState.kind === 'error' && (
          <Text variant="muted" role="alert">
            {t('dashboard.youtube.error')}
          </Text>
        )}

        {queryState.kind === 'success' && queryState.data.results.length === 0 && (
          <Text variant="muted">
            {t('dashboard.youtube.noResults', { query: queryState.data.query })}
          </Text>
        )}

        {queryState.kind === 'success' && queryState.data.results.length > 0 && (
          <ul className="space-y-2">
            {queryState.data.results.map((result) => (
              <li key={result.video_id}>
                <button
                  type="button"
                  onClick={() => selectVideo(result)}
                  className="flex w-full items-center gap-2 rounded-lg text-left hover:bg-slate-100 dark:hover:bg-slate-800"
                >
                  {result.thumbnail_url ? (
                    <img
                      src={result.thumbnail_url}
                      alt=""
                      className="h-10 w-16 shrink-0 rounded object-cover"
                    />
                  ) : (
                    <div className="h-10 w-16 shrink-0 rounded bg-slate-200 dark:bg-slate-700" />
                  )}
                  <div className="min-w-0">
                    <Text className="truncate text-sm font-medium">{result.title}</Text>
                    <Text variant="caption" className="truncate">
                      {result.channel_title}
                    </Text>
                  </div>
                </button>
              </li>
            ))}
          </ul>
        )}
      </div>
    </WidgetCard>
  )
}
