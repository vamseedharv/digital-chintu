import { Zap } from 'lucide-react'
import { useTranslation } from '../../i18n/useTranslation'
import { Text } from '../ui/Text'
import { WidgetCard } from './WidgetCard'

// Purely illustrative voice-command hints, same as the source design's own
// "Try saying" tile — there's no action to wire up here, only examples that
// point at commands other tiles/intents already (or will) handle.
export function QuickActionsTile() {
  const { t } = useTranslation()

  return (
    <WidgetCard icon={Zap} title={t('dashboard.quickActions.title')}>
      <Text>{t('dashboard.quickActions.hint1')}</Text>
      <Text variant="muted" className="mt-1">
        {t('dashboard.quickActions.hint2')}
      </Text>
    </WidgetCard>
  )
}
