import clsx from 'clsx'
import { useOutletContext } from 'react-router'
import { CheckSquare, ShoppingCart } from 'lucide-react'
import type { AppShellContext } from '../app/AppShell'
import { useSettings } from '../api/useSettings'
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
import type { IconBadgeAccent } from '../components/ui/IconBadge'
import { useTranslation } from '../i18n/useTranslation'

// Alternates the two accent hues across tiles in grid order, matching the
// reference design's own per-tile accent list — explicit here rather than
// derived from CSS nth-child, so the sequence is easy to read and reorder.
const ACCENTS: IconBadgeAccent[] = ['violet', 'cyan']

export function DashboardPage() {
  const { health, appName } = useOutletContext<AppShellContext>()
  const { t } = useTranslation()
  // Independent fetch, same as AssistantStatusPill's own useSettings() call
  // elsewhere on this page — this app doesn't share a single settings
  // cache today. Defaults to shown (true) while loading/on error, so the
  // panel never flash-hides before settings resolve.
  const { state: settingsState } = useSettings()
  const photoFrameEnabled =
    settingsState.kind === 'success' ? settingsState.data.photo_frame_enabled : true

  let accentIndex = 0
  const nextAccent = () => ACCENTS[accentIndex++ % ACCENTS.length]

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <ClockWidget />
          <GreetingWidget appName={appName} />
        </div>
        <AssistantStatusPill />
      </div>

      {/* Two-column layout on large screens (tile grid ~60% / photo frame
          ~40%), matching the reference design's own tiles/photo-frame
          split; stacks to a single column below `lg`. `items-stretch`
          makes the flex-[2] column match the (possibly tall/scrolling)
          tile column's height — that's what gives PhotoFramePanel's own
          `sticky` room to stick within as you scroll, instead of it
          having nowhere to travel and just scrolling away with the page.
          PhotoFramePanel itself stays a small fixed height (not `h-full`)
          so it doesn't grow to match its now-tall wrapper. When the Photo
          Frame setting is off, the tile grid drops the side panel and
          reflows to a full-width 3-column grid — the reference design's
          own tileCols/tilesFlex switch (see PhotoFramePanel.tsx). */}
      <div
        className={clsx(
          'flex flex-col gap-6',
          photoFrameEnabled && 'lg:flex-row lg:items-stretch',
        )}
      >
        <div
          className={clsx(
            'grid grid-cols-1 gap-6 sm:grid-cols-2',
            photoFrameEnabled ? 'flex-[3]' : 'lg:grid-cols-3',
          )}
        >
          <HealthStatus health={health} accent={nextAccent()} />
          <WeatherWidget accent={nextAccent()} />
          <CalendarWidget accent={nextAccent()} />
          <SearchWidget accent={nextAccent()} />
          <RemindersWidget accent={nextAccent()} />
          <AlarmsWidget accent={nextAccent()} />
          <NotificationsWidget accent={nextAccent()} />
          <NowPlayingWidget accent={nextAccent()} />
          <QuickActionsWidget accent={nextAccent()} />
          <PlaceholderWidget
            icon={CheckSquare}
            title={t('dashboard.todo.title')}
            description={t('dashboard.todo.description')}
            accent={nextAccent()}
          />
          <PlaceholderWidget
            icon={ShoppingCart}
            title={t('dashboard.shopping.title')}
            description={t('dashboard.shopping.description')}
            accent={nextAccent()}
          />
        </div>

        {photoFrameEnabled && (
          <div className="flex-[2]">
            <PhotoFramePanel />
          </div>
        )}
      </div>
    </div>
  )
}
