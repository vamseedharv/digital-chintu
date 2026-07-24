import type { LucideIcon } from 'lucide-react'
import { useTranslation } from '../../i18n/useTranslation'
import { Text } from '../ui/Text'
import { WidgetCard } from './WidgetCard'

export interface PlaceholderWidgetProps {
  icon: LucideIcon
  title: string
  description: string
}

// Generic "not built yet" tile for a widget whose real feature hasn't
// landed — reused for Weather/Reminders/To-do/Shopping list today. Once one
// of those features exists, its own real widget replaces this call site;
// this component itself doesn't need to change. `title`/`description` stay
// plain strings (not translation keys) — the caller (DashboardPage)
// resolves those, since it's the one that knows which widget is which.
export function PlaceholderWidget({ icon, title, description }: PlaceholderWidgetProps) {
  const { t } = useTranslation()

  return (
    <WidgetCard icon={icon} title={title}>
      <Text variant="muted">{description}</Text>
      <Text
        variant="caption"
        className="mt-3 font-medium uppercase tracking-wide text-brand-600 dark:text-brand-400"
      >
        {t('dashboard.comingSoon')}
      </Text>
    </WidgetCard>
  )
}
