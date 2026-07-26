import { CloudSun } from 'lucide-react'
import { useTranslation } from '../../i18n/useTranslation'
import type { IconBadgeAccent } from '../ui/IconBadge'
import { Text } from '../ui/Text'
import { WidgetCard } from './WidgetCard'

// A visual match for the reference design's Weather tile — there is no
// weather API integration in this app (Phase 5, unstarted), so this shows
// clearly-labeled illustrative content rather than fabricating a live
// value that would mislead a user into thinking it's real.
export function WeatherWidget({ accent }: { accent?: IconBadgeAccent }) {
  const { t } = useTranslation()

  return (
    <WidgetCard icon={CloudSun} title={t('dashboard.weather.title')} accent={accent} demo>
      <Text variant="caption">{t('dashboard.weather.rightNow')}</Text>
      <p className="mt-1 text-3xl font-semibold text-slate-900 dark:text-slate-50">
        {t('dashboard.weather.demoTemp')}
      </p>
      <Text variant="muted" className="mt-1">
        {t('dashboard.weather.demoCondition')}
      </Text>
    </WidgetCard>
  )
}
