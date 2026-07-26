import { render, screen } from '@testing-library/react'
import { createMemoryRouter, Outlet, RouterProvider } from 'react-router'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { DashboardPage } from '../../routes/DashboardPage'
import type { AppShellContext } from '../../app/AppShell'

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

function stubFetch(settingsBody: Record<string, unknown> = { available: false }) {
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
        return Promise.resolve({ ok: true, json: async () => settingsBody })
      }
      return Promise.resolve({ ok: true, json: async () => ({ available: false }) })
    }),
  )
}

describe('DashboardPage', () => {
  beforeEach(() => {
    // SearchWidget (034_Search), RemindersWidget (017_Reminders), and
    // AlarmsWidget (018_Alarms) each fetch on mount — stubbed, URL-aware,
    // so this suite never makes a real network call. No fake timers here —
    // ShimmerClock's own live tick isn't asserted on by any test below, and
    // fake timers would starve the findBy*/waitFor polling used for the
    // settings-driven assertions.
    stubFetch()
  })

  afterEach(() => {
    vi.unstubAllGlobals()
  })

  it('shows the READY pill using the configured assistant/wake word, not a hardcoded one', async () => {
    stubFetch({
      app_name: 'Jarvis',
      wake_word: 'Hey Jarvis',
      wake_word_enabled: true,
      photo_frame_enabled: false,
    })

    renderDashboard('Jarvis')

    expect(await screen.findByText('Jarvis is ready — say "Hey Jarvis"')).toBeInTheDocument()
  })

  it('falls back to a push-to-talk-only message when the wake word is disabled', async () => {
    stubFetch({ app_name: 'Chintu', wake_word_enabled: false, photo_frame_enabled: false })

    renderDashboard('Chintu')

    expect(await screen.findByText('Push-to-talk only — wake word is off')).toBeInTheDocument()
  })

  it('renders the system status and placeholder widgets', () => {
    renderDashboard()

    expect(
      screen.getByRole('heading', { level: 2, name: 'Backend connection' }),
    ).toBeInTheDocument()
    expect(screen.getByRole('heading', { level: 2, name: 'Search' })).toBeInTheDocument()
    expect(screen.getByRole('heading', { level: 2, name: 'Weather' })).toBeInTheDocument()
    expect(screen.getByRole('heading', { level: 2, name: 'Reminders' })).toBeInTheDocument()
    expect(screen.getByRole('heading', { level: 2, name: 'Alarms' })).toBeInTheDocument()
    expect(screen.getByRole('heading', { level: 2, name: 'To-do' })).toBeInTheDocument()
    expect(screen.getByRole('heading', { level: 2, name: 'Shopping list' })).toBeInTheDocument()
    expect(screen.getByRole('heading', { level: 2, name: 'Now Playing' })).toBeInTheDocument()
    expect(screen.getByRole('heading', { level: 2, name: 'Quick Actions' })).toBeInTheDocument()
  })

  it('still shows the real backend health status alongside the widgets', () => {
    renderDashboard('Chintu')

    expect(screen.getByText(/Chintu backend is ok/)).toBeInTheDocument()
  })

  it('shows the Photo Frame panel only when enabled in settings', async () => {
    stubFetch({ photo_frame_enabled: true, wake_word_enabled: false })

    renderDashboard()

    expect(await screen.findByText(/Photo Frame/)).toBeInTheDocument()
  })
})
