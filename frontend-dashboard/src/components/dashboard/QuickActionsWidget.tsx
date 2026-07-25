import { Zap } from 'lucide-react'
import { useTranslation } from '../../i18n/useTranslation'
import { Text } from '../ui/Text'
import { WidgetCard } from './WidgetCard'

// A visual match for the reference design's Quick Actions tile — a static
// list of example phrases (this app's real intent router today only
// handles greeting/what-time/who-are-you/search, see
// docs/features/015_Intent_Router.md; "play the news"/"dim the lights"/
// "set a timer" aren't registered intents), clearly labeled as a preview
// rather than implying these commands work today.
export function QuickActionsWidget() {
  const { t } = useTranslation()

  return (
    <WidgetCard icon={Zap} title={t('dashboard.quickActions.title')}>
      <Text variant="caption">{t('dashboard.quickActions.trySaying')}</Text>
      <p className="mt-1 text-xl font-semibold text-slate-900 dark:text-slate-50">
        {t('dashboard.quickActions.demoPrimary')}
      </p>
      <Text variant="muted" className="mt-1">
        {t('dashboard.quickActions.demoSecondary')}
      </Text>
      <Text
        variant="caption"
        className="mt-3 font-medium uppercase tracking-wide text-brand-600 dark:text-brand-400"
      >
        {t('dashboard.demoPreview')}
      </Text>
    </WidgetCard>
  )
}
