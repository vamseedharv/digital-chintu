import { Music } from 'lucide-react'
import { useNavigate } from 'react-router'
import { useTranslation } from '../../i18n/useTranslation'
import { Text } from '../ui/Text'
import { WidgetCard } from './WidgetCard'

// A visual match for the reference design's Now Playing tile — no Spotify/
// media integration exists in this app (Phase 5's 025_Spotify/026_YouTube
// haven't started), so this shows clearly-labeled illustrative content.
// "Open player" navigates to the new /media demo screen — the reference
// design's own "launched on demand from the Now Playing tile" — rather
// than a real playback control.
export function NowPlayingWidget() {
  const { t } = useTranslation()
  const navigate = useNavigate()

  return (
    <WidgetCard icon={Music} title={t('dashboard.nowPlaying.title')}>
      <Text variant="caption">{t('dashboard.nowPlaying.demoService')}</Text>
      <p className="mt-1 truncate text-2xl font-semibold text-slate-900 dark:text-slate-50">
        {t('dashboard.nowPlaying.demoTrack')}
      </p>
      <Text variant="muted" className="mt-1">
        {t('dashboard.nowPlaying.demoArtist')}
      </Text>
      <button
        type="button"
        onClick={() => navigate('/media')}
        className="mt-3 text-sm font-medium text-brand-600 hover:underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand-500 dark:text-brand-400"
      >
        {t('dashboard.nowPlaying.openPlayer')}
      </button>
      <Text
        variant="caption"
        className="mt-2 font-medium uppercase tracking-wide text-brand-600 dark:text-brand-400"
      >
        {t('dashboard.demoPreview')}
      </Text>
    </WidgetCard>
  )
}
