import { useOutletContext } from 'react-router'
import { CloudSun } from 'lucide-react'
import type { AppShellContext } from '../app/AppShell'
import { AlarmsWidget } from '../components/dashboard/AlarmsWidget'
import { CalendarWidget } from '../components/dashboard/CalendarWidget'
import { ClockWidget } from '../components/dashboard/ClockWidget'
import { GreetingWidget } from '../components/dashboard/GreetingWidget'
import { PlaceholderWidget } from '../components/dashboard/PlaceholderWidget'
import { NotesWidget } from '../components/dashboard/NotesWidget'
import { RemindersWidget } from '../components/dashboard/RemindersWidget'
import { SearchWidget } from '../components/dashboard/SearchWidget'
import { ShoppingListWidget } from '../components/dashboard/ShoppingListWidget'
import { TodoWidget } from '../components/dashboard/TodoWidget'
import { HealthStatus } from '../components/HealthStatus'
import { useTranslation } from '../i18n/useTranslation'

export function DashboardPage() {
  const { health, appName } = useOutletContext<AppShellContext>()
  const { t } = useTranslation()

  return (
    <div className="space-y-6">
      <GreetingWidget appName={appName} />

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
        <TodoWidget />
        <ShoppingListWidget />
        <NotesWidget />
        <CalendarWidget />
      </div>
    </div>
  )
}
