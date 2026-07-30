import { Fragment } from 'react'
import { useOutletContext } from 'react-router'
import type { AppShellContext } from '../app/AppShell'
import { useSettings } from '../api/useSettings'
import { AlarmsWidget } from '../components/dashboard/AlarmsWidget'
import { CalendarWidget } from '../components/dashboard/CalendarWidget'
import { FilesWidget } from '../components/dashboard/FilesWidget'
import { HomeAssistantWidget } from '../components/dashboard/HomeAssistantWidget'
import { NewsWidget } from '../components/dashboard/NewsWidget'
import { NotesWidget } from '../components/dashboard/NotesWidget'
import { NowPlayingTile } from '../components/dashboard/NowPlayingTile'
import { PhotoFramePanel } from '../components/dashboard/PhotoFramePanel'
import { QuickActionsTile } from '../components/dashboard/QuickActionsTile'
import { RemindersWidget } from '../components/dashboard/RemindersWidget'
import { SearchWidget } from '../components/dashboard/SearchWidget'
import { ShimmerClock } from '../components/dashboard/ShimmerClock'
import { ShoppingListWidget } from '../components/dashboard/ShoppingListWidget'
import { SpotifyWidget } from '../components/dashboard/SpotifyWidget'
import { TodoWidget } from '../components/dashboard/TodoWidget'
import { WeatherWidget } from '../components/dashboard/WeatherWidget'
import { YouTubeWidget } from '../components/dashboard/YouTubeWidget'
import { HealthStatus } from '../components/HealthStatus'
import { NotificationBell } from '../components/notifications/NotificationBell'
import { ProfileSwitcher } from '../components/profile/ProfileSwitcher'
import { DEFAULT_DASHBOARD_LAYOUT, isDashboardWidgetId } from '../dashboard/widgetLayout'
import type { DashboardWidgetId } from '../dashboard/widgetLayout'
import { FallbackNav } from '../components/voice/FallbackNav'
import { VoiceSurface } from '../components/voice/VoiceSurface'
import { useTranslation } from '../i18n/useTranslation'

// The Home screen — ported tag-by-tag from the source design's own "HOME"
// block: a 34px shimmering clock+date on the left, a READY pill + the
// manual-fallback nav toggle on the right (same slot the design's own demo
// toggle used), then a max-w-[1400px] row of the tile grid + optional Photo
// Frame panel. No sidebar, no header bar, no greeting text — the design has
// none of those, and this renders as a full-viewport kiosk surface (TV app/
// phone/tablet/laptop secondary display), not a conventional website.
export function DashboardPage() {
  const { health } = useOutletContext<AppShellContext>()
  const { t } = useTranslation()
  const { state: settingsState } = useSettings()

  const photoFrameEnabled =
    settingsState.kind === 'success' ? settingsState.data.photo_frame_enabled : false
  const wakeWordEnabled = settingsState.kind === 'success' && settingsState.data.wake_word_enabled
  const wakeWord = settingsState.kind === 'success' ? settingsState.data.wake_word : ''

  // Falls back to every widget, original order, all visible (the same
  // shape backend/app/domain/dashboard_layout.py's own
  // default_dashboard_layout() returns) while settings are still loading
  // or failed to load — the grid never renders empty just because the
  // one fetch that also drives the READY pill above hasn't resolved yet.
  const dashboardLayout =
    settingsState.kind === 'success'
      ? settingsState.data.dashboard_layout
      : DEFAULT_DASHBOARD_LAYOUT

  function renderWidget(id: DashboardWidgetId) {
    switch (id) {
      case 'health':
        return <HealthStatus health={health} />
      case 'search':
        return <SearchWidget />
      case 'weather':
        return <WeatherWidget />
      case 'reminders':
        return <RemindersWidget />
      case 'alarms':
        return <AlarmsWidget />
      case 'todo':
        return <TodoWidget />
      case 'shopping':
        return <ShoppingListWidget />
      case 'notes':
        return <NotesWidget />
      case 'calendar':
        return <CalendarWidget />
      case 'news':
        return <NewsWidget />
      case 'spotify':
        return <SpotifyWidget />
      case 'youtube':
        return <YouTubeWidget />
      case 'now_playing':
        return <NowPlayingTile />
      case 'quick_actions':
        return <QuickActionsTile />
      case 'files':
        return <FilesWidget />
      case 'home_assistant':
        return <HomeAssistantWidget />
    }
  }

  return (
    <VoiceSurface>
      {/* The design has no visible page title (the clock IS the header) —
          this is for screen readers/landmarks only. */}
      <h1 className="sr-only">{t('nav.home')}</h1>

      <div className="relative z-10 flex min-h-0 flex-1 flex-col items-center px-10 py-7">
        <div className="mb-5 flex w-full max-w-[1400px] flex-shrink-0 items-center justify-between gap-4">
          <ShimmerClock />

          <div className="flex flex-shrink-0 items-center gap-3.5">
            <div
              className="flex items-center gap-2.5 whitespace-nowrap rounded-full px-[18px] py-[9px]"
              style={
                wakeWordEnabled
                  ? {
                      background: 'oklch(0.22 0.06 155 / 0.2)',
                      border: '1px solid oklch(0.6 0.14 155 / 0.5)',
                      boxShadow: '0 0 20px oklch(0.55 0.15 155 / 0.25)',
                    }
                  : {
                      background: 'oklch(0.3 0.02 265 / 0.3)',
                      border: '1px solid oklch(0.5 0.02 265 / 0.4)',
                    }
              }
            >
              <span
                aria-hidden="true"
                className="h-2 w-2 rounded-full"
                style={{
                  background: wakeWordEnabled ? 'oklch(0.75 0.18 155)' : 'oklch(0.6 0.02 265)',
                  boxShadow: wakeWordEnabled ? '0 0 8px oklch(0.75 0.18 155)' : 'none',
                }}
              />
              <span
                className="text-sm font-semibold"
                style={{ color: wakeWordEnabled ? 'oklch(0.9 0.05 155)' : 'var(--aria-muted0)' }}
              >
                {wakeWordEnabled
                  ? t('dashboard.assistantReady', {
                      appName: health.kind === 'success' ? health.data.app_name : '',
                      wakeWord,
                    })
                  : t('dashboard.assistantPushToTalkOnly')}
              </span>
            </div>

            <ProfileSwitcher />
            <NotificationBell />
            <FallbackNav />
          </div>
        </div>

        <div className="flex w-full max-w-[1400px] flex-1 gap-6" style={{ minHeight: 0 }}>
          <div
            className="grid h-full min-w-0 gap-[18px]"
            style={{
              gridTemplateColumns: photoFrameEnabled ? 'repeat(2, 1fr)' : 'repeat(3, 1fr)',
              gridAutoRows: '1fr',
              flex: photoFrameEnabled ? '1 1 60%' : '1 1 100%',
            }}
          >
            {dashboardLayout
              .filter((item) => item.visible && isDashboardWidgetId(item.id))
              .map((item) => (
                <Fragment key={item.id}>{renderWidget(item.id as DashboardWidgetId)}</Fragment>
              ))}
          </div>

          {photoFrameEnabled && <PhotoFramePanel />}
        </div>
      </div>
    </VoiceSurface>
  )
}
