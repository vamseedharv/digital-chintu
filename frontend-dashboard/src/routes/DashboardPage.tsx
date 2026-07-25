import { useOutletContext } from 'react-router'
import { CheckSquare, CloudSun, ShoppingCart } from 'lucide-react'
import type { AppShellContext } from '../app/AppShell'
import { AlarmsWidget } from '../components/dashboard/AlarmsWidget'
import { AssistantStatusPill } from '../components/dashboard/AssistantStatusPill'
import { ClockWidget } from '../components/dashboard/ClockWidget'
import { GreetingWidget } from '../components/dashboard/GreetingWidget'
import { PlaceholderWidget } from '../components/dashboard/PlaceholderWidget'
import { RemindersWidget } from '../components/dashboard/RemindersWidget'
import { SearchWidget } from '../components/dashboard/SearchWidget'
import { HealthStatus } from '../components/HealthStatus'
import { useTranslation } from '../i18n/useTranslation'

export function DashboardPage() {
  const { health, appName } = useOutletContext<AppShellContext>()
  const { t } = useTranslation()

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <GreetingWidget appName={appName} />
        <AssistantStatusPill />
      </div>

      <div className="grid grid-cols-1 gap-6 sm:grid-cols-2 lg:grid-cols-3">
        <ClockWidget />
        <HealthStatus health={health} />
        <SearchWidget />
        <PlaceholderWidget
          icon={CloudSun}
          title={t('dashboard.weather.title')}
          description={t('dashboard.weather.description')}
        />
        <RemindersWidget />
        <AlarmsWidget />
        <PlaceholderWidget
          icon={CheckSquare}
          title={t('dashboard.todo.title')}
          description={t('dashboard.todo.description')}
        />
        <PlaceholderWidget
          icon={ShoppingCart}
          title={t('dashboard.shopping.title')}
          description={t('dashboard.shopping.description')}
        />
      </div>
    </div>
  )
}
