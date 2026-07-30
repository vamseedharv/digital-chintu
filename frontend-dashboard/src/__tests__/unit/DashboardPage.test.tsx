import { render, screen } from '@testing-library/react'
import { createMemoryRouter, Outlet, RouterProvider } from 'react-router'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { DashboardPage } from '../../routes/DashboardPage'
import type { AppShellContext } from '../../app/AppShell'
import { DEFAULT_DASHBOARD_LAYOUT } from '../../dashboard/widgetLayout'
import { MediaControllerProvider } from '../../media/MediaControllerProvider'
import { NotificationCenterProvider } from '../../notifications/NotificationCenterProvider'
import { UserAuthProvider } from '../../users/UserAuthProvider'

// NotificationCenterProvider opens a real WebSocket on mount — stubbed to
// a no-op so this suite never attempts a real connection, same reasoning
// stubFetch below exists for HTTP.
class NoopWebSocket {
  onopen: (() => void) | null = null
  onclose: (() => void) | null = null
  onerror: (() => void) | null = null
  onmessage: ((event: { data: string }) => void) | null = null
  constructor(_url: string) {}
  send(): void {}
  close(): void {}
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

  return render(
    <UserAuthProvider>
      <NotificationCenterProvider>
        <MediaControllerProvider>
          <RouterProvider router={router} />
        </MediaControllerProvider>
      </NotificationCenterProvider>
    </UserAuthProvider>,
  )
}

function stubFetch(
  settingsBody: Record<string, unknown> = { available: false },
  weatherBody: { ok: boolean; status?: number; body: unknown } = {
    ok: false,
    status: 503,
    body: { detail: 'not configured' },
  },
  newsBody: { ok: boolean; status?: number; body: unknown } = {
    ok: false,
    status: 503,
    body: { detail: 'not configured' },
  },
  spotifyBody: { ok: boolean; status?: number; body: unknown } = {
    ok: false,
    status: 503,
    body: { detail: 'not configured' },
  },
  youtubeStatusBody: { ok: boolean; status?: number; body: unknown } = {
    ok: true,
    body: { available: false },
  },
  photoStatusBody: { ok: boolean; status?: number; body: unknown } = {
    ok: true,
    body: { available: false, slide_seconds: 8 },
  },
  photosBody: { ok: boolean; status?: number; body: unknown } = {
    ok: true,
    body: { photos: [] },
  },
  nowPlayingBody: { ok: boolean; status?: number; body: unknown } = { ok: true, body: null },
) {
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
      if (url.includes('/api/v1/weather/current')) {
        return Promise.resolve({
          ok: weatherBody.ok,
          status: weatherBody.status ?? (weatherBody.ok ? 200 : 503),
          json: async () => weatherBody.body,
        })
      }
      if (url.includes('/api/v1/news/headlines')) {
        return Promise.resolve({
          ok: newsBody.ok,
          status: newsBody.status ?? (newsBody.ok ? 200 : 503),
          json: async () => newsBody.body,
        })
      }
      if (url.includes('/api/v1/spotify/playback')) {
        return Promise.resolve({
          ok: spotifyBody.ok,
          status: spotifyBody.status ?? (spotifyBody.ok ? 200 : 503),
          json: async () => spotifyBody.body,
        })
      }
      if (url.includes('/api/v1/youtube/status')) {
        return Promise.resolve({
          ok: youtubeStatusBody.ok,
          status: youtubeStatusBody.status ?? (youtubeStatusBody.ok ? 200 : 503),
          json: async () => youtubeStatusBody.body,
        })
      }
      if (url.includes('/api/v1/photos/status')) {
        return Promise.resolve({
          ok: photoStatusBody.ok,
          status: photoStatusBody.status ?? (photoStatusBody.ok ? 200 : 503),
          json: async () => photoStatusBody.body,
        })
      }
      if (url.includes('/api/v1/photos')) {
        return Promise.resolve({
          ok: photosBody.ok,
          status: photosBody.status ?? (photosBody.ok ? 200 : 503),
          json: async () => photosBody.body,
        })
      }
      if (url.includes('/api/v1/media/now-playing')) {
        return Promise.resolve({
          ok: nowPlayingBody.ok,
          status: nowPlayingBody.status ?? (nowPlayingBody.ok ? 200 : 503),
          json: async () => nowPlayingBody.body,
        })
      }
      if (url.includes('/api/v1/notifications')) {
        return Promise.resolve({
          ok: true,
          json: async () => ({ notifications: [], unread_count: 0 }),
        })
      }
      if (url.includes('/api/v1/settings')) {
        return Promise.resolve({
          ok: true,
          // DEFAULT_DASHBOARD_LAYOUT first so any test's own settingsBody
          // can still override dashboard_layout explicitly — every test
          // that doesn't care gets a real (non-undefined) value for free,
          // same reasoning DashboardPage.tsx itself falls back to that
          // constant while settings are loading.
          json: async () => ({ dashboard_layout: DEFAULT_DASHBOARD_LAYOUT, ...settingsBody }),
        })
      }
      return Promise.resolve({ ok: true, json: async () => ({ available: false }) })
    }),
  )
  vi.stubGlobal('WebSocket', NoopWebSocket)
}

describe('DashboardPage', () => {
  beforeEach(() => {
    // SearchWidget (034_Search), RemindersWidget (017_Reminders),
    // AlarmsWidget (018_Alarms), TodoWidget (019_Todo),
    // ShoppingListWidget (020_Shopping_List), NotesWidget (021_Notes),
    // CalendarWidget (022_Google_Calendar), WeatherWidget (023_Weather),
    // and NewsWidget (024_News) each fetch on mount — stubbed, URL-aware,
    // so this suite never makes a real network call.
    // No fake timers here — ShimmerClock's own live tick isn't asserted on
    // by any test below, and fake timers would starve the findBy*/waitFor
    // polling used for the settings-driven assertions.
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

  it('renders the clock, system status, and widget tiles', () => {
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
    expect(screen.getByRole('heading', { level: 2, name: 'Notes' })).toBeInTheDocument()
    expect(screen.getByRole('heading', { level: 2, name: 'Calendar' })).toBeInTheDocument()
    expect(screen.getByRole('heading', { level: 2, name: 'News' })).toBeInTheDocument()
    expect(screen.getByRole('heading', { level: 2, name: 'Spotify' })).toBeInTheDocument()
    expect(screen.getByRole('heading', { level: 2, name: 'YouTube' })).toBeInTheDocument()
    expect(screen.getByRole('heading', { level: 2, name: 'Now Playing' })).toBeInTheDocument()
    expect(screen.getByRole('heading', { level: 2, name: 'Quick Actions' })).toBeInTheDocument()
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

  it('renders the real Weather widget, not a placeholder', async () => {
    stubFetch(undefined, {
      ok: true,
      body: {
        location: 'London, GB',
        current: {
          temperature_c: 15,
          feels_like_c: 14,
          condition: 'Clear',
          description: 'clear sky',
          humidity_pct: 50,
          wind_speed_ms: 2,
          icon: '01d',
          observed_at: '2026-02-01T12:00:00Z',
        },
        forecast: [],
      },
    })

    renderDashboard()

    // A PlaceholderWidget has no form controls or live data, just a
    // "Coming soon" label — the presence of a real fetched temperature
    // proves this is the real widget, not the placeholder it replaced.
    expect(await screen.findByText('15°C')).toBeInTheDocument()
  })

  it('renders the real News widget, not a placeholder', async () => {
    stubFetch(undefined, undefined, {
      ok: true,
      body: {
        headlines: [
          {
            title: 'Big news',
            link: 'https://example.com/headline',
            published_at: '2026-02-01T14:00:00Z',
            source: 'Example News',
            summary: null,
          },
        ],
      },
    })

    renderDashboard()

    expect(await screen.findByRole('link', { name: 'Big news' })).toBeInTheDocument()
  })

  it('renders the real Spotify widget, not a placeholder', async () => {
    stubFetch(undefined, undefined, undefined, {
      ok: true,
      body: {
        is_playing: true,
        track_name: 'Big Song',
        artist_name: 'Big Artist',
        album_name: 'Big Album',
        album_art_url: null,
        progress_ms: 1000,
        duration_ms: 200000,
        device_name: 'Kitchen speaker',
      },
    })

    renderDashboard()

    expect(await screen.findByText('Big Song')).toBeInTheDocument()
  })

  it('renders the real YouTube widget, not a placeholder', async () => {
    renderDashboard()

    // A PlaceholderWidget has no form controls, just a "Coming soon"
    // label — the presence of the real search input proves this is the
    // real widget, not the placeholder it replaced.
    expect(await screen.findByPlaceholderText('Search YouTube…')).toBeInTheDocument()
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

  it('renders a real photo in the Photo Frame panel once a source is configured', async () => {
    stubFetch(
      { photo_frame_enabled: true, wake_word_enabled: false },
      undefined,
      undefined,
      undefined,
      undefined,
      { ok: true, body: { available: true, slide_seconds: 8 } },
      { ok: true, body: { photos: [{ id: 'sunset.jpg' }] } },
    )

    renderDashboard()

    const img = await screen.findByRole('img', { name: 'Photo frame slideshow image' })
    expect(img).toHaveAttribute('src', expect.stringContaining('/api/v1/photos/sunset.jpg/image'))
  })

  it('hides a widget marked not visible in dashboard_layout', async () => {
    stubFetch({
      photo_frame_enabled: false,
      wake_word_enabled: false,
      dashboard_layout: DEFAULT_DASHBOARD_LAYOUT.map((item) =>
        item.id === 'weather' ? { ...item, visible: false } : item,
      ),
    })

    renderDashboard()

    await screen.findByText(/backend is ok/i)
    expect(screen.queryByRole('heading', { name: 'Weather' })).not.toBeInTheDocument()
    // A sibling widget stays visible — hiding one doesn't hide the rest.
    expect(screen.getByRole('heading', { name: 'Reminders' })).toBeInTheDocument()
  })

  it('renders widgets in the order given by dashboard_layout', async () => {
    const health = DEFAULT_DASHBOARD_LAYOUT.find((item) => item.id === 'health')
    if (!health) throw new Error('expected a "health" entry in DEFAULT_DASHBOARD_LAYOUT')
    const reordered = [
      ...DEFAULT_DASHBOARD_LAYOUT.filter((item) => item.id !== 'health'),
      health,
    ]
    stubFetch({
      photo_frame_enabled: false,
      wake_word_enabled: false,
      dashboard_layout: reordered,
    })

    renderDashboard()

    // Waited for first: the Dashboard also renders every widget (in the
    // default order) while settings are still loading (see
    // DEFAULT_DASHBOARD_LAYOUT's own fallback role in DashboardPage.tsx)
    // — an unqualified findAllByRole('heading') would happily resolve
    // against *that* render instead of waiting for the real, reordered
    // settings response.
    await screen.findByText(/backend is ok/i)

    const headings = screen.getAllByRole('heading', { level: 2 })
    // "Backend connection" (health) was moved to the end of the layout —
    // it should now render last, not first.
    expect(headings[headings.length - 1]).toHaveTextContent('Backend connection')
  })

  it('falls back to the full default layout when settings fail to load', async () => {
    vi.stubGlobal('fetch', vi.fn().mockRejectedValue(new Error('network error')))

    renderDashboard()

    expect(await screen.findByRole('heading', { name: 'Weather' })).toBeInTheDocument()
    expect(screen.getByRole('heading', { name: 'Reminders' })).toBeInTheDocument()
  })
})
