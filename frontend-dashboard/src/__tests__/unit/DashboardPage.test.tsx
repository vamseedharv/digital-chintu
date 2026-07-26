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

describe('DashboardPage', () => {
  beforeEach(() => {
    vi.useFakeTimers()
    vi.setSystemTime(new Date(2024, 0, 1, 9, 0, 0))
    // SearchWidget (034_Search), RemindersWidget (017_Reminders),
    // AlarmsWidget (018_Alarms), TodoWidget (019_Todo),
    // ShoppingListWidget (020_Shopping_List), NotesWidget (021_Notes),
    // and CalendarWidget (022_Google_Calendar) each fetch on mount —
    // stubbed, URL-aware, so this suite never makes a real network call.
    vi.stubGlobal(
      'fetch',
      vi.fn().mockImplementation((url: string) => {
        if (url.includes('/api/v1/reminders')) {
          return Promise.resolve({ ok: true, json: async () => ({ reminders: [] }) })
        }
        if (url.includes('/api/v1/alarms')) {
          return Promise.resolve({ ok: true, json: async () => ({ alarms: [] }) })
        }
        if (url.includes('/api/v1/todos')) {
          return Promise.resolve({ ok: true, json: async () => ({ todos: [] }) })
        }
        if (url.includes('/api/v1/shopping-list')) {
          return Promise.resolve({ ok: true, json: async () => ({ items: [] }) })
        }
        if (url.includes('/api/v1/notes')) {
          return Promise.resolve({ ok: true, json: async () => ({ notes: [] }) })
        }
        if (url.includes('/api/v1/calendar/events')) {
          return Promise.resolve({ ok: true, json: async () => ({ events: [] }) })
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

  it('renders the clock, system status, and widget tiles', () => {
    renderDashboard()

    expect(screen.getByRole('heading', { level: 2, name: 'Clock' })).toBeInTheDocument()
    expect(
      screen.getByRole('heading', { level: 2, name: 'Backend connection' }),
    ).toBeInTheDocument()
    expect(screen.getByRole('heading', { level: 2, name: 'Search' })).toBeInTheDocument()
    expect(screen.getByRole('heading', { level: 2, name: 'Weather' })).toBeInTheDocument()
    expect(screen.getByRole('heading', { level: 2, name: 'Reminders' })).toBeInTheDocument()
    expect(screen.getByRole('heading', { level: 2, name: 'Alarms' })).toBeInTheDocument()
    expect(screen.getByRole('heading', { level: 2, name: 'To-do' })).toBeInTheDocument()
    expect(screen.getByRole('heading', { level: 2, name: 'Shopping list' })).toBeInTheDocument()
    expect(screen.getByRole('heading', { level: 2, name: 'Calendar' })).toBeInTheDocument()
  })

  it('renders the real Shopping List widget, not a placeholder', async () => {
    renderDashboard()

    // A PlaceholderWidget has no form controls, just a "Coming soon"
    // label — the presence of the real add-item form proves this is the
    // real widget, not the placeholder it replaced.
    expect(screen.getByLabelText('Item name')).toBeInTheDocument()
    expect(screen.getByLabelText('Quantity')).toBeInTheDocument()
  })

  it('renders the Notes widget', async () => {
    renderDashboard()

    expect(screen.getByRole('heading', { level: 2, name: 'Notes' })).toBeInTheDocument()
    expect(screen.getByLabelText('Note body')).toBeInTheDocument()
    expect(screen.getByLabelText('Search notes')).toBeInTheDocument()
  })

  it('still shows the real backend health status alongside the widgets', () => {
    renderDashboard('Chintu')

    expect(screen.getByText(/Chintu backend is ok/)).toBeInTheDocument()
  })
})
