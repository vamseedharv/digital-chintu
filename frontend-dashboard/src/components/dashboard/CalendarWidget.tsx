import { CalendarClock } from 'lucide-react'
import { useTranslation } from '../../i18n/useTranslation'
import type { IconBadgeAccent } from '../ui/IconBadge'
import { Text } from '../ui/Text'
import { WidgetCard } from './WidgetCard'

// A visual match for the reference design's Calendar tile — no calendar
// integration exists in this app (Phase 4's 022_Google_Calendar hasn't
// started), so this shows clearly-labeled illustrative content, not a
// fabricated live event.
export function CalendarWidget({ accent }: { accent?: IconBadgeAccent }) {
  const { t } = useTranslation()

  return (
    <WidgetCard icon={CalendarClock} title={t('dashboard.calendar.title')} accent={accent} demo>
      <Text variant="caption">{t('dashboard.calendar.nextUp')}</Text>
      <p className="mt-1 text-3xl font-semibold text-slate-900 dark:text-slate-50">
        {t('dashboard.calendar.demoTime')}
      </p>
      <Text variant="muted" className="mt-1">
        {t('dashboard.calendar.demoEvent')}
      </Text>
    </WidgetCard>
  )
}
