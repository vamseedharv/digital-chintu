import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { createMemoryRouter, RouterProvider } from 'react-router'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { routes } from '../../app/router'
import { DEFAULT_DASHBOARD_LAYOUT } from '../../dashboard/widgetLayout'
import { I18nProvider } from '../../i18n/I18nProvider'
import { MediaControllerProvider } from '../../media/MediaControllerProvider'
import { NotificationCenterProvider } from '../../notifications/NotificationCenterProvider'
import { AppearanceProvider } from '../../theme/AppearanceProvider'
import { ThemeProvider } from '../../theme/ThemeProvider'
import { UserAuthProvider } from '../../users/UserAuthProvider'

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
// since each reads its own list key off whatever comes back), /weather/
// current, /news/headlines, and /spotify/playback each get a 503
// unavailable (WeatherWidget/NewsWidget/SpotifyWidget, 023_Weather/
// 024_News/025_Spotify, same reasoning) — /spotify/status (fetched by
// SettingsPage's own SpotifySettingsSection, not the dashboard) gets a
// fully-unconfigured status body, /youtube/status (fetched by
// YouTubeWidget itself, 026_YouTube) gets an unavailable body too, and
// /photos/status (fetched by PhotoFrameSlideshow, 027_Photo_Frame) gets
// an unavailable body as well, and /media/now-playing (fetched by
// useNowPlaying, 028_Media_Controller) gets `null` — everything else
// (health, search status) falls back to a health-shaped body, same as
// before this feature existed.
function mockBackendFetch(settingsBody: Record<string, unknown>) {
  return vi.fn().mockImplementation((url: string) => {
    if (url.includes('/api/v1/settings')) {
      // DEFAULT_DASHBOARD_LAYOUT first so any test's own settingsBody can
      // still override dashboard_layout explicitly — see
      // DashboardPage.test.tsx's identical fallback for why.
      return Promise.resolve({
        ok: true,
        json: async () => ({ dashboard_layout: DEFAULT_DASHBOARD_LAYOUT, ...settingsBody }),
      })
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
    if (url.includes('/api/v1/weather/current')) {
      return Promise.resolve({
        ok: false,
        status: 503,
        json: async () => ({ detail: 'not configured' }),
      })
    }
    if (url.includes('/api/v1/news/headlines')) {
      return Promise.resolve({
        ok: false,
        status: 503,
        json: async () => ({ detail: 'not configured' }),
      })
    }
    if (url.includes('/api/v1/spotify/playback')) {
      return Promise.resolve({
        ok: false,
        status: 503,
        json: async () => ({ detail: 'not configured' }),
      })
    }
    if (url.includes('/api/v1/spotify/status')) {
      return Promise.resolve({
        ok: true,
        json: async () => ({ configured: false, connected: false }),
      })
    }
    if (url.includes('/api/v1/youtube/status')) {
      return Promise.resolve({ ok: true, json: async () => ({ available: false }) })
    }
    if (url.includes('/api/v1/photos/status')) {
      return Promise.resolve({
        ok: true,
        json: async () => ({ available: false, slide_seconds: 8 }),
      })
    }
    if (url.includes('/api/v1/media/now-playing')) {
      return Promise.resolve({ ok: true, json: async () => null })
    }
    if (url.includes('/api/v1/notifications')) {
      return Promise.resolve({
        ok: true,
        json: async () => ({ notifications: [], unread_count: 0 }),
      })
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
      <AppearanceProvider>
        <I18nProvider>
          <UserAuthProvider>
            <NotificationCenterProvider>
              <MediaControllerProvider>
                <RouterProvider router={router} />
              </MediaControllerProvider>
            </NotificationCenterProvider>
          </UserAuthProvider>
        </I18nProvider>
      </AppearanceProvider>
    </ThemeProvider>,
  )
}

// Opens the manual-navigation fallback (components/voice/FallbackNav.tsx —
// there is no persistent sidebar/top bar in this kiosk surface, see
// app/AppShell.tsx) and clicks the given link by name.
async function navigateViaFallback(user: ReturnType<typeof userEvent.setup>, linkName: string) {
  await user.click(screen.getByRole('button', { name: /manual navigation|navegación manual/i }))
  await user.click(screen.getByRole('link', { name: linkName }))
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
    window.localStorage.clear()
  })

  it('sets the document title to the configured app name', async () => {
    renderApp()

    await waitFor(() => {
      expect(document.title).toBe('Chintu')
    })
  })

  it('shows the backend health status once loaded', async () => {
    renderApp()

    // NowPlayingTile (028_Media_Controller) also renders its own,
    // separate `role="status"` span while its now-playing fetch is in
    // flight — disambiguate by text rather than assuming there's only
    // one status region on the page.
    const statuses = screen.getAllByRole('status')
    expect(statuses.some((el) => /checking backend health/i.test(el.textContent ?? ''))).toBe(true)

    await waitFor(() => {
      expect(screen.getByText(/Chintu backend is ok/)).toBeInTheDocument()
    })
  })

  it('renders the dashboard widgets as a full-screen kiosk surface, no sidebar/top bar', async () => {
    renderApp()

    // No sidebar/top-bar chrome — see app/AppShell.tsx.
    expect(screen.queryByRole('navigation', { name: 'Primary' })).not.toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Open navigation' })).not.toBeInTheDocument()

    expect(screen.getByRole('heading', { level: 2, name: 'Weather' })).toBeInTheDocument()
    expect(screen.getByRole('heading', { level: 2, name: 'Reminders' })).toBeInTheDocument()
  })

  it('renders the real Todo widget on the dashboard, not a placeholder', async () => {
    renderApp()

    await waitFor(() => {
      expect(screen.getByText('Push-to-talk only — wake word is off')).toBeInTheDocument()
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
      expect(screen.getByText('Push-to-talk only — wake word is off')).toBeInTheDocument()
    })
    expect(screen.getByRole('heading', { level: 2, name: 'Shopping list' })).toBeInTheDocument()
    expect(screen.getByLabelText('Item name')).toBeInTheDocument()
    expect(screen.getByLabelText('Quantity')).toBeInTheDocument()
  })

  it('renders the Notes widget on the dashboard', async () => {
    renderApp()

    await waitFor(() => {
      expect(screen.getByText('Push-to-talk only — wake word is off')).toBeInTheDocument()
    })
    expect(screen.getByRole('heading', { level: 2, name: 'Notes' })).toBeInTheDocument()
    expect(screen.getByLabelText('Note body')).toBeInTheDocument()
    expect(screen.getByLabelText('Search notes')).toBeInTheDocument()
  })

  it('renders the Calendar widget on the dashboard', async () => {
    renderApp()

    await waitFor(() => {
      expect(screen.getByText('Push-to-talk only — wake word is off')).toBeInTheDocument()
    })
    expect(screen.getByRole('heading', { level: 2, name: 'Calendar' })).toBeInTheDocument()
    await waitFor(() => {
      expect(screen.getByText('No upcoming events.')).toBeInTheDocument()
    })
  })

  it('renders the Weather widget on the dashboard', async () => {
    renderApp()

    await waitFor(() => {
      expect(screen.getByText('Push-to-talk only — wake word is off')).toBeInTheDocument()
    })
    expect(screen.getByRole('heading', { level: 2, name: 'Weather' })).toBeInTheDocument()
    await waitFor(() => {
      expect(screen.getByText(/Weather isn't connected yet/)).toBeInTheDocument()
    })
  })

  it('renders the News widget on the dashboard', async () => {
    renderApp()

    await waitFor(() => {
      expect(screen.getByText('Push-to-talk only — wake word is off')).toBeInTheDocument()
    })
    expect(screen.getByRole('heading', { level: 2, name: 'News' })).toBeInTheDocument()
    await waitFor(() => {
      expect(screen.getByText(/News isn't connected yet/)).toBeInTheDocument()
    })
  })

  it('shows an error state when the backend is unreachable', async () => {
    vi.stubGlobal('fetch', vi.fn().mockRejectedValue(new Error('network error')))

    renderApp()

    await waitFor(() => {
      expect(screen.getByRole('alert')).toHaveTextContent('Could not reach the backend')
    })
  })

  it('redirects to onboarding when it has not been completed yet', async () => {
    vi.stubGlobal(
      'fetch',
      mockBackendFetch({ app_name: 'Chintu', default_theme: 'system', onboarding_complete: false }),
    )

    renderApp()

    await waitFor(() => {
      expect(screen.getByText('Step 1 of 3 — Name Your Assistant')).toBeInTheDocument()
    })
  })

  it('does not redirect to onboarding once it has been completed', async () => {
    renderApp()

    expect(screen.getByRole('heading', { level: 2, name: 'Weather' })).toBeInTheDocument()
    expect(screen.queryByText('Step 1 of 3 — Name Your Assistant')).not.toBeInTheDocument()
  })

  it('shows the 404 page for an unknown route', () => {
    renderApp(['/does-not-exist'])

    expect(screen.getByRole('heading', { name: 'Page not found' })).toBeInTheDocument()
  })

  it('navigates to the Settings page via the manual-navigation fallback', async () => {
    const user = userEvent.setup()
    renderApp()

    await navigateViaFallback(user, 'Settings')

    expect(screen.getByRole('heading', { level: 1, name: 'Settings' })).toBeInTheDocument()
  })

  it('navigates to the Conversation page via the manual-navigation fallback', async () => {
    const user = userEvent.setup()
    renderApp()

    await navigateViaFallback(user, 'Conversation')

    expect(screen.getByRole('heading', { name: 'Conversation', hidden: true })).toBeInTheDocument()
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
        photo_frame_enabled: true,
      }),
    )

    const user = userEvent.setup()
    renderApp()

    await waitFor(() => {
      expect(screen.getByText('Chintu está listo — di "Hey Chintu"')).toBeInTheDocument()
    })

    await navigateViaFallback(user, 'Ajustes')

    expect(screen.getByRole('heading', { level: 1, name: 'Ajustes' })).toBeInTheDocument()
    expect(screen.getByLabelText('Nombre del asistente')).toBeInTheDocument()
  })
})
