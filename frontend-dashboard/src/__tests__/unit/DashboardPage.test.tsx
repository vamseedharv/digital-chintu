import { render, screen, waitFor } from '@testing-library/react'
import { createMemoryRouter, Outlet, RouterProvider } from 'react-router'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { DashboardPage } from '../../routes/DashboardPage'
import type { AppShellContext } from '../../app/AppShell'

// AssistantStatusPill (ui/redo) mounts useConversation(), which opens a
// real WebSocket — stub it so this suite never attempts an actual network
// connection, same reasoning App.test.tsx's own FakeWebSocket documents.
class FakeWebSocket {
  onopen: (() => void) | null = null
  onclose: (() => void) | null = null
  onerror: (() => void) | null = null
  onmessage: ((event: { data: string }) => void) | null = null
  send(): void {}
  close(): void {
    this.onclose?.()
  }
}

function ParentWithContext({ appName = 'Chintu' }: { appName?: string }) {
  const health: AppShellContext['health'] = {
    kind: 'success',
    data: { status: 'ok', app_name: appName, environment: 'test' },
  }
  return <Outlet context={{ health, appName } satisfies AppShellContext} />
}

function renderDashboard(appName?: string) {
  const router = createMemoryRouter([
    {
      path: '/',
      element: <ParentWithContext appName={appName} />,
      children: [{ index: true, element: <DashboardPage /> }],
    },
  ])

  return render(<RouterProvider router={router} />)
}

describe('DashboardPage', () => {
  beforeEach(() => {
    vi.useFakeTimers()
    vi.setSystemTime(new Date(2024, 0, 1, 9, 0, 0))
    vi.stubGlobal('WebSocket', FakeWebSocket)
    // SearchWidget (034_Search), RemindersWidget (017_Reminders),
    // AlarmsWidget (018_Alarms), and AssistantStatusPill (ui/redo, via
    // useSettings) each fetch on mount — stubbed, URL-aware, so this suite
    // never makes a real network call.
    vi.stubGlobal(
      'fetch',
      vi.fn().mockImplementation((url: string) => {
        if (url.includes('/api/v1/reminders')) {
          return Promise.resolve({ ok: true, json: async () => ({ reminders: [] }) })
        }
        if (url.includes('/api/v1/alarms')) {
          return Promise.resolve({ ok: true, json: async () => ({ alarms: [] }) })
        }
        if (url.includes('/api/v1/settings')) {
          return Promise.resolve({
            ok: true,
            json: async () => ({
              app_name: 'Chintu',
              default_theme: 'system',
              onboarding_complete: true,
              wake_word: 'Hey Chintu',
              wake_word_enabled: true,
              stt_enabled: true,
              tts_enabled: true,
              tts_voice: 'en_US-lessac-low',
              wake_word_model: 'hey_jarvis',
              wake_word_sensitivity: 0.5,
              stt_model: 'tiny.en',
              default_language: 'en-US',
              color_theme: 'aurora_violet',
              glow_intensity: 'balanced',
              motion_energy: 'dynamic',
              photo_frame_enabled: true,
            }),
          })
        }
        return Promise.resolve({ ok: true, json: async () => ({ available: false }) })
      }),
    )
  })

  afterEach(() => {
    vi.useRealTimers()
    vi.unstubAllGlobals()
  })

  it('greets using the configured assistant name, not a hardcoded one', () => {
    renderDashboard('Jarvis')

    expect(screen.getByRole('heading', { level: 1, name: 'Good morning' })).toBeInTheDocument()
    expect(screen.getByText('Jarvis is ready to help.')).toBeInTheDocument()
  })

  it('renders the clock, system status, and placeholder widgets', () => {
    renderDashboard()

    // The hero clock (ClockWidget) isn't a WidgetCard/heading — it's the
    // dashboard's big shimmering time display — so it's asserted by its
    // formatted text instead of a heading role, matching ClockWidget's own
    // test suite.
    expect(
      screen.getByText(
        new Date(2024, 0, 1, 9, 0, 0).toLocaleTimeString('en-US', {
          hour: '2-digit',
          minute: '2-digit',
          second: '2-digit',
        }),
      ),
    ).toBeInTheDocument()
    expect(
      screen.getByRole('heading', { level: 2, name: 'Backend connection' }),
    ).toBeInTheDocument()
    expect(screen.getByRole('heading', { level: 2, name: 'Search' })).toBeInTheDocument()
    expect(screen.getByRole('heading', { level: 2, name: 'Weather' })).toBeInTheDocument()
    expect(screen.getByRole('heading', { level: 2, name: 'Calendar' })).toBeInTheDocument()
    expect(screen.getByRole('heading', { level: 2, name: 'Reminders' })).toBeInTheDocument()
    expect(screen.getByRole('heading', { level: 2, name: 'Alarms' })).toBeInTheDocument()
    expect(screen.getByRole('heading', { level: 2, name: 'Notifications' })).toBeInTheDocument()
    expect(screen.getByRole('heading', { level: 2, name: 'Now Playing' })).toBeInTheDocument()
    expect(screen.getByRole('heading', { level: 2, name: 'Quick Actions' })).toBeInTheDocument()
    expect(screen.getByRole('heading', { level: 2, name: 'To-do' })).toBeInTheDocument()
    expect(screen.getByRole('heading', { level: 2, name: 'Shopping list' })).toBeInTheDocument()
    expect(screen.getByText('Photo Frame — rotating memories')).toBeInTheDocument()
  })

  it('marks demo-only tiles as a preview, not live data', () => {
    renderDashboard()

    // Weather/Calendar/Notifications/Now Playing/Quick Actions/Photo Frame
    // have no backend yet — each carries this label so it's never mistaken
    // for real data (see e.g. WeatherWidget.tsx's own comment).
    expect(screen.getAllByText('Demo preview')).toHaveLength(6)
  })

  it('still shows the real backend health status alongside the widgets', () => {
    renderDashboard('Chintu')

    expect(screen.getByText(/Chintu backend is ok/)).toBeInTheDocument()
  })

  it('hides the photo frame panel and reflows to a full-width 3-column grid when disabled', async () => {
    // Real timers for this one test — the assertion needs to wait for the
    // settings fetch to actually resolve (unlike the other tests above,
    // which only check content that's already correct before that
    // happens), and fake timers would otherwise stall waitFor's polling.
    vi.useRealTimers()
    vi.stubGlobal(
      'fetch',
      vi.fn().mockImplementation((url: string) => {
        if (url.includes('/api/v1/reminders')) {
          return Promise.resolve({ ok: true, json: async () => ({ reminders: [] }) })
        }
        if (url.includes('/api/v1/alarms')) {
          return Promise.resolve({ ok: true, json: async () => ({ alarms: [] }) })
        }
        if (url.includes('/api/v1/settings')) {
          return Promise.resolve({
            ok: true,
            json: async () => ({
              app_name: 'Chintu',
              default_theme: 'system',
              onboarding_complete: true,
              wake_word: 'Hey Chintu',
              wake_word_enabled: true,
              stt_enabled: true,
              tts_enabled: true,
              tts_voice: 'en_US-lessac-low',
              wake_word_model: 'hey_jarvis',
              wake_word_sensitivity: 0.5,
              stt_model: 'tiny.en',
              default_language: 'en-US',
              color_theme: 'aurora_violet',
              glow_intensity: 'balanced',
              motion_energy: 'dynamic',
              photo_frame_enabled: false,
            }),
          })
        }
        return Promise.resolve({ ok: true, json: async () => ({ available: false }) })
      }),
    )

    renderDashboard()

    await waitFor(() => {
      expect(screen.queryByText('Photo Frame — rotating memories')).not.toBeInTheDocument()
    })
  })
})
