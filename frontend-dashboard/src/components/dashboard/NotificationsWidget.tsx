import { Inbox } from 'lucide-react'
import { useTranslation } from '../../i18n/useTranslation'
import type { IconBadgeAccent } from '../ui/IconBadge'
import { Text } from '../ui/Text'
import { WidgetCard } from './WidgetCard'

// A visual match for the reference design's Notifications tile — this app
// has no notification system yet (029_Notifications hasn't started; see
// 017_Reminders/018_Alarms's own LoggingNotificationSink stand-in), so
// this shows clearly-labeled illustrative content, not fabricated live
// notifications. Uses `Inbox` (not `Bell`) since RemindersWidget already
// uses `Bell` — distinct icons for distinct tiles in the same grid.
export function NotificationsWidget({ accent }: { accent?: IconBadgeAccent }) {
  const { t } = useTranslation()

  return (
    <WidgetCard icon={Inbox} title={t('dashboard.notifications.title')} accent={accent} demo>
      <Text variant="caption">{t('dashboard.notifications.unread')}</Text>
      <p className="mt-1 text-3xl font-semibold text-slate-900 dark:text-slate-50">
        {t('dashboard.notifications.demoCount')}
      </p>
      <Text variant="muted" className="mt-1">
        {t('dashboard.notifications.demoDetail')}
      </Text>
    </WidgetCard>
  )
}
