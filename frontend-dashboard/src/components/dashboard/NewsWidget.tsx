import { Newspaper } from 'lucide-react'
import type { NewsHeadlineResponse } from '../../api/news'
import { useNews } from '../../api/useNews'
import { INTL_TAG } from '../../i18n/translations'
import { useTranslation } from '../../i18n/useTranslation'
import { Text } from '../ui/Text'
import { WidgetCard } from './WidgetCard'

interface NewsHeadlineRowProps {
  headline: NewsHeadlineResponse
}

// Deliberately doesn't render `headline.summary` — this is a headline
// feed (see docs/features/024_News.md's scope), not a full-article
// reader; the title itself, linking out to the source, is the whole
// point of the tile.
function NewsHeadlineRow({ headline }: NewsHeadlineRowProps) {
  const { locale } = useTranslation()
  const intlTag = INTL_TAG[locale]

  return (
    <li>
      <a
        href={headline.link}
        target="_blank"
        rel="noopener noreferrer"
        className="text-sm font-medium text-slate-700 hover:underline dark:text-slate-300"
      >
        {headline.title}
      </a>
      {(headline.source || headline.published_at) && (
        <Text variant="caption">
          {[
            headline.source,
            headline.published_at
              ? new Date(headline.published_at).toLocaleString(intlTag, {
                  dateStyle: 'medium',
                  timeStyle: 'short',
                })
              : null,
          ]
            .filter(Boolean)
            .join(' · ')}
        </Text>
      )}
    </li>
  )
}

// 024_News's dashboard entry point — a real, functioning widget (not a
// placeholder). Read-only, same "fetch on mount" shape as
// CalendarWidget/RemindersWidget.
export function NewsWidget() {
  const { t } = useTranslation()
  const { newsState } = useNews()

  return (
    <WidgetCard icon={Newspaper} title={t('dashboard.news.title')}>
      {/* No loading indicator for the initial fetch, and no role="alert"
          here — same reasoning CalendarWidget's own comment gives: this
          widget's brief initial "loading" state renders nothing rather
          than competing with HealthStatus's own role="status"/alert
          regions while both mount-time fetches are in flight together. */}
      {newsState.kind === 'unavailable' && (
        <Text variant="muted">{t('dashboard.news.unavailable')}</Text>
      )}

      {newsState.kind === 'error' && (
        <Text variant="muted">{t('dashboard.news.loadError')}</Text>
      )}

      {newsState.kind === 'success' && newsState.data.length === 0 && (
        <Text variant="muted">{t('dashboard.news.empty')}</Text>
      )}

      {newsState.kind === 'success' && newsState.data.length > 0 && (
        <ul className="space-y-3">
          {newsState.data.map((headline) => (
            <NewsHeadlineRow key={headline.link} headline={headline} />
          ))}
        </ul>
      )}
    </WidgetCard>
  )
}
