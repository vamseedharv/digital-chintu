import { render, screen, waitFor } from '@testing-library/react'
import { createMemoryRouter, RouterProvider } from 'react-router'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { routes } from '../../app/router'
import { I18nProvider } from '../../i18n/I18nProvider'
import { ThemeProvider } from '../../theme/ThemeProvider'

// Navigating to /conversation mounts useConversation, which opens a real
// WebSocket — stub it so that never attempts an actual network connection
// (jsdom's own WebSocket would otherwise try to reach ws://localhost:8000).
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

// Shared URL-aware fetch mock: /settings gets the caller's settingsBody,
// /reminders, /alarms, /todos, /shopping-list, /notes, and
// /calendar/events each get an empty list
// (RemindersWidget/AlarmsWidget/TodoWidget/ShoppingListWidget/
// NotesWidget/CalendarWidget, 017_Reminders/018_Alarms/019_Todo/
// 020_Shopping_List/021_Notes/022_Google_Calendar, fetch on mount — a
// malformed body would crash their render, not just show stale data,
// since each reads its own list key off whatever comes back), everything
// else (health, search status) falls back to a health-shaped body, same
// as before this feature existed.
function mockBackendFetch(settingsBody: Record<string, unknown>) {
  return vi.fn().mockImplementation((url: string) => {
    if (url.includes('/api/v1/settings')) {
      return Promise.resolve({ ok: true, json: async () => settingsBody })
    }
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
    return Promise.resolve({
      ok: true,
      json: async () => ({ status: 'ok', app_name: 'Chintu', environment: 'test' }),
    })
  })
}

function renderApp(initialEntries: string[] = ['/']) {
  const router = createMemoryRouter(routes, { initialEntries })
  return render(
    <ThemeProvider>
      <I18nProvider>
        <RouterProvider router={router} />
      </I18nProvider>
    </ThemeProvider>,
  )
}

describe('App', () => {
  beforeEach(() => {
    vi.stubGlobal('WebSocket', FakeWebSocket)

    // URL-aware: AppShell now fetches both /health (app name, connectivity)
    // and /settings (the onboarding-complete gate). Default to onboarding
    // already complete so existing tests exercise the normal app, not a
    // redirect to /onboarding — a dedicated test below covers that gate.
    vi.stubGlobal(
      'fetch',
      mockBackendFetch({ app_name: 'Chintu', default_theme: 'system', onboarding_complete: true }),
    )
  })

  afterEach(() => {
    vi.unstubAllGlobals()
  })

  it('renders the app name in the sidebar', () => {
    renderApp()
    expect(screen.getByText('Digital Chintu')).toBeInTheDocument()
  })

  it('shows the backend health status once loaded', async () => {
    renderApp()

    expect(screen.getByRole('status')).toHaveTextContent(/checking backend health/i)

    await waitFor(() => {
      expect(screen.getByText(/Chintu backend is ok/)).toBeInTheDocument()
    })
  })

  it('renders the dashboard widgets, greeting the configured app name', async () => {
    renderApp()

    await waitFor(() => {
      expect(screen.getByText('Chintu is ready to help.')).toBeInTheDocument()
    })
    expect(screen.getByRole('heading', { level: 2, name: 'Clock' })).toBeInTheDocument()
    expect(screen.getByRole('heading', { level: 2, name: 'Weather' })).toBeInTheDocument()
  })

  it('renders the real Todo widget on the dashboard, not a placeholder', async () => {
    renderApp()

    await waitFor(() => {
      expect(screen.getByText('Chintu is ready to help.')).toBeInTheDocument()
    })
    // A PlaceholderWidget has no form controls, just a "Coming soon" label
    // — the presence of the real add-todo form proves this is the real
    // widget, not the placeholder it replaced.
    expect(screen.getByRole('heading', { level: 2, name: 'To-do' })).toBeInTheDocument()
    expect(screen.getByLabelText('To-do title')).toBeInTheDocument()
    expect(screen.getByLabelText('Due (optional)')).toBeInTheDocument()
  })

  it('renders the real Shopping List widget on the dashboard, not a placeholder', async () => {
    renderApp()

    await waitFor(() => {
      expect(screen.getByText('Chintu is ready to help.')).toBeInTheDocument()
    })
    expect(screen.getByRole('heading', { level: 2, name: 'Shopping list' })).toBeInTheDocument()
    expect(screen.getByLabelText('Item name')).toBeInTheDocument()
    expect(screen.getByLabelText('Quantity')).toBeInTheDocument()
  })

  it('renders the Notes widget on the dashboard', async () => {
    renderApp()

    await waitFor(() => {
      expect(screen.getByText('Chintu is ready to help.')).toBeInTheDocument()
    })
    expect(screen.getByRole('heading', { level: 2, name: 'Notes' })).toBeInTheDocument()
    expect(screen.getByLabelText('Note body')).toBeInTheDocument()
    expect(screen.getByLabelText('Search notes')).toBeInTheDocument()
  })

  it('renders the Calendar widget on the dashboard', async () => {
    renderApp()

    await waitFor(() => {
      expect(screen.getByText('Chintu is ready to help.')).toBeInTheDocument()
    })
    expect(screen.getByRole('heading', { level: 2, name: 'Calendar' })).toBeInTheDocument()
    await waitFor(() => {
      expect(screen.getByText('No upcoming events.')).toBeInTheDocument()
    })
  })

  it('shows an error state when the backend is unreachable', async () => {
    vi.stubGlobal('fetch', vi.fn().mockRejectedValue(new Error('network error')))

    renderApp()

    await waitFor(() => {
      expect(screen.getByRole('alert')).toHaveTextContent('Could not reach the backend')
    })
  })

  it('toggles between light and dark mode', async () => {
    const { user } = await import('@testing-library/user-event').then((m) => ({
      user: m.default.setup(),
    }))

    renderApp()

    const toggle = screen.getByRole('button', { name: /switch to (dark|light) mode/i })
    const initialLabel = toggle.textContent

    await user.click(toggle)

    expect(toggle.textContent).not.toBe(initialLabel)
  })

  it('redirects to onboarding when it has not been completed yet', async () => {
    vi.stubGlobal(
      'fetch',
      mockBackendFetch({ app_name: 'Chintu', default_theme: 'system', onboarding_complete: false }),
    )

    renderApp()

    await waitFor(() => {
      expect(screen.getByRole('heading', { level: 1, name: 'Welcome' })).toBeInTheDocument()
    })
  })

  it('does not redirect to onboarding once it has been completed', async () => {
    renderApp()

    await waitFor(() => {
      expect(screen.getByText('Chintu is ready to help.')).toBeInTheDocument()
    })
    expect(screen.queryByRole('heading', { level: 1, name: 'Welcome' })).not.toBeInTheDocument()
  })

  it('shows the 404 page for an unknown route', () => {
    renderApp(['/does-not-exist'])

    expect(screen.getByRole('heading', { name: 'Page not found' })).toBeInTheDocument()
  })

  it('navigates to the Settings page via the sidebar link', async () => {
    const { user } = await import('@testing-library/user-event').then((m) => ({
      user: m.default.setup(),
    }))

    renderApp()

    await user.click(screen.getByRole('link', { name: /settings/i }))

    expect(screen.getByRole('heading', { level: 1, name: 'Settings' })).toBeInTheDocument()
  })

  it('navigates to the Conversation page via the sidebar link', async () => {
    const { user } = await import('@testing-library/user-event').then((m) => ({
      user: m.default.setup(),
    }))

    renderApp()

    await user.click(screen.getByRole('link', { name: /conversation/i }))

    expect(screen.getByRole('heading', { level: 1, name: 'Conversation' })).toBeInTheDocument()
  })

  it('opens the mobile nav when the hamburger button is clicked', async () => {
    const { user } = await import('@testing-library/user-event').then((m) => ({
      user: m.default.setup(),
    }))

    renderApp()

    // The mobile nav only renders (at all, in the DOM) while open — its
    // "Close navigation" button is a reliable marker for that, since the
    // always-present desktop Sidebar shares the same "Primary" nav label
    // (they're mutually exclusive only via CSS, which jsdom doesn't apply).
    expect(screen.queryByRole('button', { name: 'Close navigation' })).not.toBeInTheDocument()

    await user.click(screen.getByRole('button', { name: 'Open navigation' }))

    expect(screen.getByRole('button', { name: 'Close navigation' })).toBeInTheDocument()

    await user.click(screen.getByRole('button', { name: 'Close navigation' }))

    // AnimatePresence keeps the element mounted for its exit transition.
    await waitFor(() => {
      expect(screen.queryByRole('button', { name: 'Close navigation' })).not.toBeInTheDocument()
    })
  })

  // 032_Multilingual: the dashboard's display language tracks the
  // DB-backed default_language setting (not a separate "UI language" one —
  // see i18n/I18nProvider.tsx). Spanish is one of this repo's two verified
  // end-to-end languages, alongside English (every other test in this file).
  it('renders the whole app in Spanish when default_language is es-ES', async () => {
    vi.stubGlobal(
      'fetch',
      mockBackendFetch({
        app_name: 'Chintu',
        default_theme: 'system',
        onboarding_complete: true,
        wake_word: 'Hey Chintu',
        wake_word_enabled: true,
        stt_enabled: true,
        tts_enabled: true,
        tts_voice: 'es_ES-davefx-medium',
        wake_word_model: 'hey_jarvis',
        wake_word_sensitivity: 0.5,
        stt_model: 'small',
        default_language: 'es-ES',
      }),
    )

    renderApp()

    await waitFor(() => {
      expect(screen.getByText('Chintu está listo para ayudar.')).toBeInTheDocument()
    })
    expect(screen.getByRole('link', { name: 'Ajustes' })).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Conversación' })).toBeInTheDocument()

    const { user } = await import('@testing-library/user-event').then((m) => ({
      user: m.default.setup(),
    }))
    await user.click(screen.getByRole('link', { name: 'Ajustes' }))

    expect(screen.getByRole('heading', { level: 1, name: 'Ajustes' })).toBeInTheDocument()
    expect(screen.getByLabelText('Nombre del asistente')).toBeInTheDocument()
    expect(screen.getByRole('heading', { level: 2, name: 'Voz' })).toBeInTheDocument()
  })
})
