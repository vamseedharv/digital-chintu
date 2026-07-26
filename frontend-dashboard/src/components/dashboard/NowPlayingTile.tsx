import { Music2 } from 'lucide-react'
import { Link } from 'react-router'
import { useTranslation } from '../../i18n/useTranslation'
import { Text } from '../ui/Text'
import { WidgetCard } from './WidgetCard'

// A stand-in for 028_Media_Controller, which hasn't started yet (see
// CLAUDE.md) — no backend exists to report a real "now playing" track, so
// this stays placeholder data, same "define the surface, ship an honest
// stub" discipline as 017_Reminders' NotificationSink. The tile itself is
// real: it's a genuine link into the full Media screen (routes/MediaPage.tsx)
// — swapping in a real player/track feed later only changes what's shown
// here, not the navigation.
export function NowPlayingTile() {
  const { t } = useTranslation()

  return (
    <WidgetCard icon={Music2} title={t('dashboard.nowPlaying.title')}>
      <Text>{t('dashboard.nowPlaying.placeholderTrack')}</Text>
      <Text variant="muted" className="mt-1">
        {t('dashboard.nowPlaying.placeholderSub')}
      </Text>
      <Link
        to="/media"
        className="mt-3 inline-block text-xs font-medium uppercase tracking-wide text-brand-600 hover:underline dark:text-brand-400"
      >
        {t('dashboard.nowPlaying.open')}
      </Link>
    </WidgetCard>
  )
}
