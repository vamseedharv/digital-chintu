import { useOutletContext } from 'react-router'
import { CheckSquare, ShoppingCart } from 'lucide-react'
import type { AppShellContext } from '../app/AppShell'
import { AlarmsWidget } from '../components/dashboard/AlarmsWidget'
import { AssistantStatusPill } from '../components/dashboard/AssistantStatusPill'
import { CalendarWidget } from '../components/dashboard/CalendarWidget'
import { ClockWidget } from '../components/dashboard/ClockWidget'
import { GreetingWidget } from '../components/dashboard/GreetingWidget'
import { NotificationsWidget } from '../components/dashboard/NotificationsWidget'
import { NowPlayingWidget } from '../components/dashboard/NowPlayingWidget'
import { PhotoFramePanel } from '../components/dashboard/PhotoFramePanel'
import { PlaceholderWidget } from '../components/dashboard/PlaceholderWidget'
import { QuickActionsWidget } from '../components/dashboard/QuickActionsWidget'
import { RemindersWidget } from '../components/dashboard/RemindersWidget'
import { SearchWidget } from '../components/dashboard/SearchWidget'
import { WeatherWidget } from '../components/dashboard/WeatherWidget'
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
        <WeatherWidget />
        <CalendarWidget />
        <SearchWidget />
        <RemindersWidget />
        <AlarmsWidget />
        <NotificationsWidget />
        <NowPlayingWidget />
        <QuickActionsWidget />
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
        <PhotoFramePanel />
      </div>
    </div>
  )
}
