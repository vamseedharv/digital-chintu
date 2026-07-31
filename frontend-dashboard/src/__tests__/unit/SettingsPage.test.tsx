import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { SettingsPage } from '../../routes/SettingsPage'
import type { SettingsResponse } from '../../api/settings'
import type { SpotifyStatusResponse } from '../../api/spotify'
import { DEFAULT_DASHBOARD_LAYOUT } from '../../dashboard/widgetLayout'
import { NotificationCenterProvider } from '../../notifications/NotificationCenterProvider'
import { AppearanceProvider } from '../../theme/AppearanceProvider'
import { ThemeProvider } from '../../theme/ThemeProvider'
import { UserAuthProvider } from '../../users/UserAuthProvider'

// NotificationBell (rendered by SettingsPage since 029_Notifications)
// needs a NotificationCenterProvider ancestor, which itself opens a
// WebSocket on mount — stubbed to a no-op so this suite never attempts a
// real connection.
class NoopWebSocket {
  onopen: (() => void) | null = null
  onclose: (() => void) | null = null
  onerror: (() => void) | null = null
  onmessage: ((event: { data: string }) => void) | null = null
  constructor(_url: string) {}
  send(): void {}
  close(): void {}
}

function renderPage() {
  return render(
    <ThemeProvider>
      <AppearanceProvider>
        <MemoryRouter>
          <UserAuthProvider>
            <NotificationCenterProvider>
              <SettingsPage />
            </NotificationCenterProvider>
          </UserAuthProvider>
        </MemoryRouter>
      </AppearanceProvider>
    </ThemeProvider>,
  )
}

// A full, valid SettingsResponse — every test's fetch mock starts from this
// and overrides only what it cares about, so adding a field to the backend
// contract doesn't force every test in this file to change.
const baseSettings: SettingsResponse = {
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
  google_calendar_ics_url: null,
  photo_frame_enabled: true,
  weather_location: null,
  news_feed_url: null,
  homeassistant_base_url: null,
  dashboard_layout: DEFAULT_DASHBOARD_LAYOUT,
  browser_wake_word_enabled: false,
}

function okResponse(data: unknown) {
  return { ok: true, json: async () => data }
}

// SpotifySettingsSection (025_Spotify) fetches its own status on mount
// once the form renders — independent of, and concurrent with, whatever
// this test is exercising — so every test's fetch mock has to be
// URL/method-aware rather than relying on call *order* (the same reason
// the weather-api-key tests below already dispatch on
// `init?.method`/`url`, not `mock.calls[N]`). `patchSettings` defaults to
// `getSettings` so a save "succeeds" with the same shape unless a test
// overrides it; `spotifyStatus` defaults to fully unconfigured.
function stubSettingsFetch(
  options: {
    getSettings?: SettingsResponse
    patchSettings?: SettingsResponse
    spotifyStatus?: SpotifyStatusResponse
    onOtherCall?: (
      url: string,
      init: RequestInit | undefined,
    ) => { ok: boolean; status?: number; json: () => Promise<unknown> } | undefined
  } = {},
) {
  const getSettings = options.getSettings ?? baseSettings
  const patchSettings = options.patchSettings ?? getSettings
  const spotifyStatus: SpotifyStatusResponse = options.spotifyStatus ?? {
    configured: false,
    connected: false,
  }

  const fetchMock = vi.fn().mockImplementation((url: string, init?: RequestInit) => {
    if (url.includes('/api/v1/spotify/status')) {
      return Promise.resolve(okResponse(spotifyStatus))
    }
    if (url.includes('/api/v1/notifications')) {
      return Promise.resolve(okResponse({ notifications: [], unread_count: 0 }))
    }
    const custom = options.onOtherCall?.(url, init)
    if (custom) return Promise.resolve(custom)
    if (url.includes('/api/v1/settings') && init?.method === 'PATCH') {
      return Promise.resolve(okResponse(patchSettings))
    }
    if (url.includes('/api/v1/settings')) {
      return Promise.resolve(okResponse(getSettings))
    }
    return Promise.resolve(okResponse(getSettings))
  })
  vi.stubGlobal('fetch', fetchMock)
  return fetchMock
}

function findCall(
  fetchMock: ReturnType<typeof vi.fn>,
  predicate: (url: string, init: RequestInit | undefined) => boolean,
): [string, RequestInit] {
  const call = fetchMock.mock.calls.find(([url, init]) =>
    predicate(url as string, init as RequestInit | undefined),
  )
  if (!call) throw new Error('Expected call not found')
  return call as [string, RequestInit]
}

function findPatchCall(fetchMock: ReturnType<typeof vi.fn>): [string, RequestInit] {
  return findCall(
    fetchMock,
    (url, init) => url.includes('/api/v1/settings') && init?.method === 'PATCH',
  )
}

describe('SettingsPage', () => {
  beforeEach(() => {
    stubSettingsFetch()
    vi.stubGlobal('WebSocket', NoopWebSocket)
  })

  afterEach(() => {
    vi.unstubAllGlobals()
    window.localStorage.clear()
  })

  it('shows a loading state before settings arrive', () => {
    renderPage()

    expect(screen.getByRole('status')).toHaveTextContent(/loading settings/i)
  })

  it('populates the assistant/theme fields with the fetched settings', async () => {
    renderPage()

    await waitFor(() => {
      expect(screen.getByLabelText('Assistant name')).toHaveValue('Chintu')
    })
    expect(screen.getByLabelText('Theme')).toHaveValue('system')
  })

  it('populates the voice section with the fetched settings', async () => {
    renderPage()

    // Waits on the language field specifically — several of this form's
    // local draft states default to the same value the fixture happens to
    // fetch (e.g. wake word model), which would let a `waitFor` on one of
    // those resolve before the fetch-driven effect has actually run at all.
    // The language field's default ('') genuinely differs from the fetched
    // value ('en-US'), so waiting on it actually proves the effect ran.
    await waitFor(() => {
      expect(screen.getByLabelText('Speech-to-text language')).toHaveValue('en-US')
    })
    expect(screen.getByLabelText('Wake word')).toHaveValue('hey_jarvis')
    expect(screen.getByLabelText('Wake word sensitivity')).toHaveValue('0.5')
    expect(screen.getByText('50%')).toBeInTheDocument()
    expect(screen.getByLabelText('Listening mode')).toHaveValue('true')
    expect(screen.getByLabelText('Speech-to-text')).toHaveValue('true')
    expect(screen.getByLabelText('Speech-to-text model')).toHaveValue('tiny.en')
    expect(screen.getByLabelText('Text-to-speech')).toHaveValue('true')
    expect(screen.getByLabelText('Text-to-speech voice')).toHaveValue('en_US-lessac-low')
  })

  it('shows an error state when settings fail to load', async () => {
    vi.stubGlobal('fetch', vi.fn().mockRejectedValue(new Error('network error')))

    renderPage()

    await waitFor(() => {
      expect(screen.getByRole('alert')).toHaveTextContent('Could not load settings')
    })
  })

  it('saves an edited assistant name and shows confirmation', async () => {
    const user = userEvent.setup()
    const fetchMock = stubSettingsFetch({ patchSettings: { ...baseSettings, app_name: 'Jarvis' } })

    renderPage()

    await waitFor(() => {
      expect(screen.getByLabelText('Assistant name')).toHaveValue('Chintu')
    })

    const input = screen.getByLabelText('Assistant name')
    await user.clear(input)
    await user.type(input, 'Jarvis')
    await user.click(screen.getByRole('button', { name: 'Save' }))

    await waitFor(() => {
      expect(screen.getByText('Saved.')).toBeInTheDocument()
    })

    const [, requestInit] = findPatchCall(fetchMock)
    expect(JSON.parse(requestInit.body as string)).toEqual({
      app_name: 'Jarvis',
      default_theme: 'system',
      wake_word_model: 'hey_jarvis',
      wake_word_sensitivity: 0.5,
      wake_word_enabled: true,
      browser_wake_word_enabled: false,
      stt_enabled: true,
      stt_model: 'tiny.en',
      default_language: 'en-US',
      tts_enabled: true,
      tts_voice: 'en_US-lessac-low',
      google_calendar_ics_url: null,
      photo_frame_enabled: true,
      weather_location: null,
      news_feed_url: null,
      homeassistant_base_url: null,
      dashboard_layout: DEFAULT_DASHBOARD_LAYOUT,
    })
  })

  it('saves an edited theme selection', async () => {
    const user = userEvent.setup()
    const fetchMock = stubSettingsFetch({
      patchSettings: { ...baseSettings, default_theme: 'dark' },
    })

    renderPage()

    await waitFor(() => {
      expect(screen.getByLabelText('Theme')).toHaveValue('system')
    })

    await user.selectOptions(screen.getByLabelText('Theme'), 'dark')
    await user.click(screen.getByRole('button', { name: 'Save' }))

    await waitFor(() => {
      expect(screen.getByText('Saved.')).toBeInTheDocument()
    })

    const [, requestInit] = findPatchCall(fetchMock)
    expect(JSON.parse(requestInit.body as string)).toMatchObject({ default_theme: 'dark' })
  })

  it('saves a changed wake word selection', async () => {
    const user = userEvent.setup()
    const fetchMock = stubSettingsFetch({
      patchSettings: { ...baseSettings, wake_word_model: 'alexa' },
    })

    renderPage()

    await waitFor(() => {
      expect(screen.getByLabelText('Wake word')).toHaveValue('hey_jarvis')
    })

    await user.selectOptions(screen.getByLabelText('Wake word'), 'alexa')
    await user.click(screen.getByRole('button', { name: 'Save' }))

    await waitFor(() => {
      expect(screen.getByText('Saved.')).toBeInTheDocument()
    })

    const [, requestInit] = findPatchCall(fetchMock)
    expect(JSON.parse(requestInit.body as string)).toMatchObject({ wake_word_model: 'alexa' })
  })

  it('saves an adjusted wake word sensitivity', async () => {
    const fetchMock = stubSettingsFetch({
      patchSettings: { ...baseSettings, wake_word_sensitivity: 0.8 },
    })

    renderPage()

    await waitFor(() => {
      expect(screen.getByLabelText('Wake word sensitivity')).toHaveValue('0.5')
    })

    const { fireEvent } = await import('@testing-library/react')
    fireEvent.change(screen.getByLabelText('Wake word sensitivity'), { target: { value: '0.8' } })
    expect(screen.getByText('80%')).toBeInTheDocument()

    const user = userEvent.setup()
    await user.click(screen.getByRole('button', { name: 'Save' }))

    await waitFor(() => {
      expect(screen.getByText('Saved.')).toBeInTheDocument()
    })

    const [, requestInit] = findPatchCall(fetchMock)
    expect(JSON.parse(requestInit.body as string)).toMatchObject({ wake_word_sensitivity: 0.8 })
  })

  it('saves a switch to push-to-talk-only listening mode', async () => {
    const user = userEvent.setup()
    const fetchMock = stubSettingsFetch({
      patchSettings: { ...baseSettings, wake_word_enabled: false },
    })

    renderPage()

    await waitFor(() => {
      expect(screen.getByLabelText('Listening mode')).toHaveValue('true')
    })

    await user.selectOptions(screen.getByLabelText('Listening mode'), 'false')
    await user.click(screen.getByRole('button', { name: 'Save' }))

    await waitFor(() => {
      expect(screen.getByText('Saved.')).toBeInTheDocument()
    })

    const [, requestInit] = findPatchCall(fetchMock)
    expect(JSON.parse(requestInit.body as string)).toMatchObject({ wake_word_enabled: false })
  })

  it('saves a changed speech-to-text model and language', async () => {
    const user = userEvent.setup()
    const fetchMock = stubSettingsFetch({
      patchSettings: { ...baseSettings, stt_model: 'base', default_language: 'hi-IN' },
    })

    renderPage()

    await waitFor(() => {
      expect(screen.getByLabelText('Speech-to-text model')).toHaveValue('tiny.en')
    })

    await user.selectOptions(screen.getByLabelText('Speech-to-text model'), 'base')
    const languageInput = screen.getByLabelText('Speech-to-text language')
    await user.clear(languageInput)
    await user.type(languageInput, 'hi-IN')
    await user.click(screen.getByRole('button', { name: 'Save' }))

    await waitFor(() => {
      expect(screen.getByText('Saved.')).toBeInTheDocument()
    })

    const [, requestInit] = findPatchCall(fetchMock)
    expect(JSON.parse(requestInit.body as string)).toMatchObject({
      stt_model: 'base',
      default_language: 'hi-IN',
    })
  })

  it('saves a changed TTS voice', async () => {
    const user = userEvent.setup()
    const fetchMock = stubSettingsFetch({
      patchSettings: { ...baseSettings, tts_voice: 'en_US-amy-medium' },
    })

    renderPage()

    await waitFor(() => {
      expect(screen.getByLabelText('Text-to-speech voice')).toHaveValue('en_US-lessac-low')
    })

    const voiceInput = screen.getByLabelText('Text-to-speech voice')
    await user.clear(voiceInput)
    await user.type(voiceInput, 'en_US-amy-medium')
    await user.click(screen.getByRole('button', { name: 'Save' }))

    await waitFor(() => {
      expect(screen.getByText('Saved.')).toBeInTheDocument()
    })

    const [, requestInit] = findPatchCall(fetchMock)
    expect(JSON.parse(requestInit.body as string)).toMatchObject({ tts_voice: 'en_US-amy-medium' })
  })

  it('populates the calendar section with the fetched settings', async () => {
    stubSettingsFetch({
      getSettings: {
        ...baseSettings,
        google_calendar_ics_url: 'https://calendar.google.com/calendar/ical/secret.ics',
      },
    })

    renderPage()

    await waitFor(() => {
      expect(screen.getByLabelText('Google Calendar iCal address')).toHaveValue(
        'https://calendar.google.com/calendar/ical/secret.ics',
      )
    })
  })

  it('saves a newly-entered calendar feed URL', async () => {
    const user = userEvent.setup()
    const fetchMock = stubSettingsFetch({
      patchSettings: {
        ...baseSettings,
        google_calendar_ics_url: 'https://calendar.google.com/calendar/ical/secret.ics',
      },
    })

    renderPage()

    await waitFor(() => {
      expect(screen.getByLabelText('Assistant name')).toHaveValue('Chintu')
    })

    await user.type(
      screen.getByLabelText('Google Calendar iCal address'),
      'https://calendar.google.com/calendar/ical/secret.ics',
    )
    await user.click(screen.getByRole('button', { name: 'Save' }))

    await waitFor(() => {
      expect(screen.getByText('Saved.')).toBeInTheDocument()
    })

    const [, requestInit] = findPatchCall(fetchMock)
    expect(JSON.parse(requestInit.body as string)).toMatchObject({
      google_calendar_ics_url: 'https://calendar.google.com/calendar/ical/secret.ics',
    })
  })

  it('clears the calendar feed URL by saving a blank field as null', async () => {
    const user = userEvent.setup()
    const fetchMock = stubSettingsFetch({
      getSettings: { ...baseSettings, google_calendar_ics_url: 'https://example.com/cal.ics' },
      patchSettings: { ...baseSettings, google_calendar_ics_url: null },
    })

    renderPage()

    await waitFor(() => {
      expect(screen.getByLabelText('Google Calendar iCal address')).toHaveValue(
        'https://example.com/cal.ics',
      )
    })

    await user.clear(screen.getByLabelText('Google Calendar iCal address'))
    await user.click(screen.getByRole('button', { name: 'Save' }))

    await waitFor(() => {
      expect(screen.getByText('Saved.')).toBeInTheDocument()
    })

    const [, requestInit] = findPatchCall(fetchMock)
    expect(JSON.parse(requestInit.body as string)).toMatchObject({
      google_calendar_ics_url: null,
    })
  })

  it('populates the weather location field with the fetched settings', async () => {
    stubSettingsFetch({ getSettings: { ...baseSettings, weather_location: 'London,GB' } })

    renderPage()

    await waitFor(() => {
      expect(screen.getByLabelText('Weather location')).toHaveValue('London,GB')
    })
  })

  it('saves a newly-entered weather location', async () => {
    const user = userEvent.setup()
    const fetchMock = stubSettingsFetch({
      patchSettings: { ...baseSettings, weather_location: 'Paris,FR' },
    })

    renderPage()

    await waitFor(() => {
      expect(screen.getByLabelText('Assistant name')).toHaveValue('Chintu')
    })

    await user.type(screen.getByLabelText('Weather location'), 'Paris,FR')
    await user.click(screen.getByRole('button', { name: 'Save' }))

    await waitFor(() => {
      expect(screen.getByText('Saved.')).toBeInTheDocument()
    })

    const [, requestInit] = findPatchCall(fetchMock)
    expect(JSON.parse(requestInit.body as string)).toMatchObject({
      weather_location: 'Paris,FR',
    })
  })

  it('clears the weather location by saving a blank field as null', async () => {
    const user = userEvent.setup()
    const fetchMock = stubSettingsFetch({
      getSettings: { ...baseSettings, weather_location: 'London,GB' },
      patchSettings: { ...baseSettings, weather_location: null },
    })

    renderPage()

    await waitFor(() => {
      expect(screen.getByLabelText('Weather location')).toHaveValue('London,GB')
    })

    await user.clear(screen.getByLabelText('Weather location'))
    await user.click(screen.getByRole('button', { name: 'Save' }))

    await waitFor(() => {
      expect(screen.getByText('Saved.')).toBeInTheDocument()
    })

    const [, requestInit] = findPatchCall(fetchMock)
    expect(JSON.parse(requestInit.body as string)).toMatchObject({ weather_location: null })
  })

  it('populates the news feed URL field with the fetched settings', async () => {
    stubSettingsFetch({
      getSettings: { ...baseSettings, news_feed_url: 'https://example.com/feed.xml' },
    })

    renderPage()

    await waitFor(() => {
      expect(screen.getByLabelText('News feed URL')).toHaveValue('https://example.com/feed.xml')
    })
  })

  it('saves a newly-entered news feed URL', async () => {
    const user = userEvent.setup()
    const fetchMock = stubSettingsFetch({
      patchSettings: { ...baseSettings, news_feed_url: 'https://example.com/feed.xml' },
    })

    renderPage()

    await waitFor(() => {
      expect(screen.getByLabelText('Assistant name')).toHaveValue('Chintu')
    })

    await user.type(screen.getByLabelText('News feed URL'), 'https://example.com/feed.xml')
    await user.click(screen.getByRole('button', { name: 'Save' }))

    await waitFor(() => {
      expect(screen.getByText('Saved.')).toBeInTheDocument()
    })

    const [, requestInit] = findPatchCall(fetchMock)
    expect(JSON.parse(requestInit.body as string)).toMatchObject({
      news_feed_url: 'https://example.com/feed.xml',
    })
  })

  it('clears the news feed URL by saving a blank field as null', async () => {
    const user = userEvent.setup()
    const fetchMock = stubSettingsFetch({
      getSettings: { ...baseSettings, news_feed_url: 'https://example.com/feed.xml' },
      patchSettings: { ...baseSettings, news_feed_url: null },
    })

    renderPage()

    await waitFor(() => {
      expect(screen.getByLabelText('News feed URL')).toHaveValue('https://example.com/feed.xml')
    })

    await user.clear(screen.getByLabelText('News feed URL'))
    await user.click(screen.getByRole('button', { name: 'Save' }))

    await waitFor(() => {
      expect(screen.getByText('Saved.')).toBeInTheDocument()
    })

    const [, requestInit] = findPatchCall(fetchMock)
    expect(JSON.parse(requestInit.body as string)).toMatchObject({ news_feed_url: null })
  })

  it('populates the Home Assistant URL field with the fetched settings', async () => {
    stubSettingsFetch({
      getSettings: { ...baseSettings, homeassistant_base_url: 'http://ha.local:8123' },
    })

    renderPage()

    await waitFor(() => {
      expect(screen.getByLabelText('Home Assistant URL')).toHaveValue('http://ha.local:8123')
    })
  })

  it('saves a newly-entered Home Assistant URL', async () => {
    const user = userEvent.setup()
    const fetchMock = stubSettingsFetch({
      patchSettings: { ...baseSettings, homeassistant_base_url: 'http://ha.local:8123' },
    })

    renderPage()

    await waitFor(() => {
      expect(screen.getByLabelText('Assistant name')).toHaveValue('Chintu')
    })

    await user.type(screen.getByLabelText('Home Assistant URL'), 'http://ha.local:8123')
    await user.click(screen.getByRole('button', { name: 'Save' }))

    await waitFor(() => {
      expect(screen.getByText('Saved.')).toBeInTheDocument()
    })

    const [, requestInit] = findPatchCall(fetchMock)
    expect(JSON.parse(requestInit.body as string)).toMatchObject({
      homeassistant_base_url: 'http://ha.local:8123',
    })
  })

  it('clears the Home Assistant URL by saving a blank field as null', async () => {
    const user = userEvent.setup()
    const fetchMock = stubSettingsFetch({
      getSettings: { ...baseSettings, homeassistant_base_url: 'http://ha.local:8123' },
      patchSettings: { ...baseSettings, homeassistant_base_url: null },
    })

    renderPage()

    await waitFor(() => {
      expect(screen.getByLabelText('Home Assistant URL')).toHaveValue('http://ha.local:8123')
    })

    await user.clear(screen.getByLabelText('Home Assistant URL'))
    await user.click(screen.getByRole('button', { name: 'Save' }))

    await waitFor(() => {
      expect(screen.getByText('Saved.')).toBeInTheDocument()
    })

    const [, requestInit] = findPatchCall(fetchMock)
    expect(JSON.parse(requestInit.body as string)).toMatchObject({
      homeassistant_base_url: null,
    })
  })

  it('saves a new Home Assistant access token via its own endpoint, not the settings PATCH', async () => {
    const user = userEvent.setup()
    const fetchMock = stubSettingsFetch({
      onOtherCall: (url, init) => {
        if (url.includes('/api/v1/plugins/home-assistant/token') && init?.method === 'PUT') {
          return { ok: true, json: async () => ({ configured: true }) }
        }
        return undefined
      },
    })

    renderPage()

    await waitFor(() => {
      expect(screen.getByLabelText('Assistant name')).toHaveValue('Chintu')
    })

    await user.type(screen.getByLabelText('Long-lived access token'), 'super-secret-token')
    await user.click(screen.getByRole('button', { name: 'Save token' }))

    await waitFor(() => {
      expect(screen.getByText('Token saved.')).toBeInTheDocument()
    })

    const putCall = findCall(
      fetchMock,
      (url, init) => url.includes('/api/v1/plugins/home-assistant/token') && init?.method === 'PUT',
    )
    expect(JSON.parse(putCall[1].body as string)).toEqual({ token: 'super-secret-token' })
    expect(screen.getByLabelText('Long-lived access token')).toHaveValue('')
  })

  it('clears a configured Home Assistant access token', async () => {
    const user = userEvent.setup()
    const fetchMock = stubSettingsFetch({
      onOtherCall: (url, init) => {
        if (url.includes('/api/v1/plugins/home-assistant/token') && init?.method === 'DELETE') {
          return { ok: true, json: async () => undefined }
        }
        return undefined
      },
    })

    renderPage()

    await waitFor(() => {
      expect(screen.getByLabelText('Assistant name')).toHaveValue('Chintu')
    })

    await user.click(screen.getByRole('button', { name: 'Clear token' }))

    await waitFor(() => {
      expect(screen.getByText('Token cleared.')).toBeInTheDocument()
    })

    findCall(
      fetchMock,
      (url, init) => url.includes('/api/v1/plugins/home-assistant/token') && init?.method === 'DELETE',
    )
  })

  it('shows an error message when saving the Home Assistant token fails', async () => {
    const user = userEvent.setup()
    stubSettingsFetch({
      onOtherCall: (url, init) => {
        if (url.includes('/api/v1/plugins/home-assistant/token') && init?.method === 'PUT') {
          return { ok: false, status: 503, json: async () => ({}) }
        }
        return undefined
      },
    })

    renderPage()

    await waitFor(() => {
      expect(screen.getByLabelText('Assistant name')).toHaveValue('Chintu')
    })

    await user.type(screen.getByLabelText('Long-lived access token'), 'super-secret-token')
    await user.click(screen.getByRole('button', { name: 'Save token' }))

    await waitFor(() => {
      expect(screen.getByText('Could not save the token.')).toBeInTheDocument()
    })
  })

  it('saves a new OpenWeatherMap API key via its own endpoint, not the settings PATCH', async () => {
    const user = userEvent.setup()
    const fetchMock = stubSettingsFetch({
      onOtherCall: (url, init) => {
        if (url.includes('/api/v1/weather/api-key') && init?.method === 'PUT') {
          return { ok: true, json: async () => ({ configured: true }) }
        }
        return undefined
      },
    })

    renderPage()

    await waitFor(() => {
      expect(screen.getByLabelText('Assistant name')).toHaveValue('Chintu')
    })

    await user.type(screen.getByLabelText('OpenWeatherMap API key'), 'super-secret-key')
    await user.click(screen.getByRole('button', { name: 'Save key' }))

    await waitFor(() => {
      expect(screen.getByText('API key saved.')).toBeInTheDocument()
    })

    const putCall = findCall(
      fetchMock,
      (url, init) => url.includes('/api/v1/weather/api-key') && init?.method === 'PUT',
    )
    expect(JSON.parse(putCall[1].body as string)).toEqual({ api_key: 'super-secret-key' })
    // The typed key is cleared from the input immediately after saving —
    // there is nothing to redisplay, since GET /api/v1/settings never
    // echoes a Secret back (see docs/architecture/06_SECURITY.md).
    expect(screen.getByLabelText('OpenWeatherMap API key')).toHaveValue('')
  })

  it('clears a configured OpenWeatherMap API key', async () => {
    const user = userEvent.setup()
    const fetchMock = stubSettingsFetch({
      onOtherCall: (url, init) => {
        if (url.includes('/api/v1/weather/api-key') && init?.method === 'DELETE') {
          return { ok: true, json: async () => ({ configured: false }) }
        }
        return undefined
      },
    })

    renderPage()

    await waitFor(() => {
      expect(screen.getByLabelText('Assistant name')).toHaveValue('Chintu')
    })

    await user.click(screen.getByRole('button', { name: 'Clear key' }))

    await waitFor(() => {
      expect(screen.getByText('API key cleared.')).toBeInTheDocument()
    })

    findCall(
      fetchMock,
      (url, init) => url.includes('/api/v1/weather/api-key') && init?.method === 'DELETE',
    )
  })

  it('shows an error message when saving the API key fails', async () => {
    const user = userEvent.setup()
    stubSettingsFetch({
      onOtherCall: (url, init) => {
        if (url.includes('/api/v1/weather/api-key') && init?.method === 'PUT') {
          return { ok: false, status: 503, json: async () => ({}) }
        }
        return undefined
      },
    })

    renderPage()

    await waitFor(() => {
      expect(screen.getByLabelText('Assistant name')).toHaveValue('Chintu')
    })

    await user.type(screen.getByLabelText('OpenWeatherMap API key'), 'super-secret-key')
    await user.click(screen.getByRole('button', { name: 'Save key' }))

    await waitFor(() => {
      expect(screen.getByText('Could not save the API key.')).toBeInTheDocument()
    })
  })

  it('links to /onboarding so setup can be re-run', async () => {
    renderPage()

    await waitFor(() => {
      expect(screen.getByLabelText('Assistant name')).toHaveValue('Chintu')
    })

    expect(screen.getByRole('link', { name: 'Run setup again' })).toHaveAttribute(
      'href',
      '/onboarding',
    )
  })

  it('saves a disabled Photo Frame panel setting', async () => {
    const user = userEvent.setup()
    const fetchMock = stubSettingsFetch({
      patchSettings: { ...baseSettings, photo_frame_enabled: false },
    })

    renderPage()

    await waitFor(() => {
      expect(screen.getByLabelText('Photo Frame panel')).toHaveValue('true')
    })

    await user.selectOptions(screen.getByLabelText('Photo Frame panel'), 'false')
    await user.click(screen.getByRole('button', { name: 'Save' }))

    await waitFor(() => {
      expect(screen.getByText('Saved.')).toBeInTheDocument()
    })

    const [, requestInit] = findPatchCall(fetchMock)
    expect(JSON.parse(requestInit.body as string)).toMatchObject({ photo_frame_enabled: false })
  })

  it('defaults the browser wake-word toggle to disabled', async () => {
    stubSettingsFetch({})

    renderPage()

    await waitFor(() => {
      expect(screen.getByLabelText('Listen in this browser')).toHaveValue('false')
    })
  })

  it('saves an enabled browser wake-word setting', async () => {
    const user = userEvent.setup()
    const fetchMock = stubSettingsFetch({
      patchSettings: { ...baseSettings, browser_wake_word_enabled: true },
    })

    renderPage()

    await waitFor(() => {
      expect(screen.getByLabelText('Listen in this browser')).toHaveValue('false')
    })

    await user.selectOptions(screen.getByLabelText('Listen in this browser'), 'true')
    await user.click(screen.getByRole('button', { name: 'Save' }))

    await waitFor(() => {
      expect(screen.getByText('Saved.')).toBeInTheDocument()
    })

    const [, requestInit] = findPatchCall(fetchMock)
    expect(JSON.parse(requestInit.body as string)).toMatchObject({
      browser_wake_word_enabled: true,
    })
  })

  it('applies an appearance change immediately, without needing Save', async () => {
    const user = userEvent.setup()
    const fetchMock = stubSettingsFetch()

    renderPage()

    await waitFor(() => {
      expect(screen.getByLabelText('Color theme')).toHaveValue('Aurora Violet')
    })
    // The initial settings GET, SpotifySettingsSection's own status GET
    // (fired once the form renders), NotificationCenterProvider's own
    // history GET (029_Notifications), and UserAuthProvider's own
    // auth-status + user-list GETs (037_User_Profiles) — all mount-time
    // reads, none triggered by the interaction below.
    await waitFor(() => {
      expect(fetchMock.mock.calls).toHaveLength(5)
    })

    await user.selectOptions(screen.getByLabelText('Color theme'), 'Sunset Amber')

    expect(screen.getByLabelText('Color theme')).toHaveValue('Sunset Amber')
    // No additional network call was made for a purely-local appearance
    // preference.
    expect(fetchMock.mock.calls).toHaveLength(5)
  })

  it('shows an error message when saving fails, without losing the typed draft', async () => {
    const user = userEvent.setup()
    const fetchMock = vi.fn().mockImplementation((url: string, init?: RequestInit) => {
      if (url.includes('/api/v1/spotify/status')) {
        return Promise.resolve(okResponse({ configured: false, connected: false }))
      }
      if (url.includes('/api/v1/notifications')) {
        return Promise.resolve(okResponse({ notifications: [], unread_count: 0 }))
      }
      if (url.includes('/api/v1/settings') && init?.method === 'PATCH') {
        return Promise.reject(new Error('network error'))
      }
      return Promise.resolve(okResponse(baseSettings))
    })
    vi.stubGlobal('fetch', fetchMock)

    renderPage()

    await waitFor(() => {
      expect(screen.getByLabelText('Assistant name')).toHaveValue('Chintu')
    })

    await user.click(screen.getByRole('button', { name: 'Save' }))

    await waitFor(() => {
      expect(screen.getByRole('alert')).toHaveTextContent('Could not save settings')
    })
    expect(screen.getByLabelText('Assistant name')).toHaveValue('Chintu')
  })

  it('shows the Spotify section reflecting an unconfigured integration', async () => {
    stubSettingsFetch({ spotifyStatus: { configured: false, connected: false } })

    renderPage()

    await waitFor(() => {
      expect(screen.getByText('Not configured.')).toBeInTheDocument()
    })
    expect(screen.queryByRole('button', { name: 'Connect Spotify' })).not.toBeInTheDocument()
  })

  it('saves Spotify client credentials via their own endpoint, not the settings PATCH', async () => {
    const user = userEvent.setup()
    const fetchMock = stubSettingsFetch({
      onOtherCall: (url, init) => {
        if (url.includes('/api/v1/spotify/credentials') && init?.method === 'PUT') {
          return { ok: true, json: async () => ({ configured: true }) }
        }
        return undefined
      },
    })

    renderPage()

    await waitFor(() => {
      expect(screen.getByLabelText('Assistant name')).toHaveValue('Chintu')
    })

    await user.type(screen.getByLabelText('Spotify client ID'), 'client-abc')
    await user.type(screen.getByLabelText('Spotify client secret'), 'secret-xyz')
    await user.click(screen.getByRole('button', { name: 'Save credentials' }))

    await waitFor(() => {
      expect(screen.getByText('Credentials saved.')).toBeInTheDocument()
    })

    const putCall = findCall(
      fetchMock,
      (url, init) => url.includes('/api/v1/spotify/credentials') && init?.method === 'PUT',
    )
    expect(JSON.parse(putCall[1].body as string)).toEqual({
      client_id: 'client-abc',
      client_secret: 'secret-xyz',
    })
    expect(screen.getByLabelText('Spotify client ID')).toHaveValue('')
  })

  it('shows a Connect button once Spotify credentials are configured', async () => {
    stubSettingsFetch({ spotifyStatus: { configured: true, connected: false } })

    renderPage()

    await waitFor(() => {
      expect(screen.getByText('Configured — not connected yet.')).toBeInTheDocument()
    })
    expect(screen.getByRole('button', { name: 'Connect Spotify' })).toBeInTheDocument()
  })

  it('shows a Disconnect button once Spotify is connected', async () => {
    const user = userEvent.setup()
    const fetchMock = stubSettingsFetch({
      spotifyStatus: { configured: true, connected: true },
      onOtherCall: (url, init) => {
        if (url.includes('/api/v1/spotify/disconnect') && init?.method === 'DELETE') {
          return { ok: true, status: 204, json: async () => ({}) }
        }
        return undefined
      },
    })

    renderPage()

    await waitFor(() => {
      expect(screen.getByText('Connected.')).toBeInTheDocument()
    })

    await user.click(screen.getByRole('button', { name: 'Disconnect Spotify' }))

    await waitFor(() => {
      findCall(
        fetchMock,
        (url, init) => url.includes('/api/v1/spotify/disconnect') && init?.method === 'DELETE',
      )
    })
  })

  it('saves a new YouTube Data API key via its own endpoint, not the settings PATCH', async () => {
    const user = userEvent.setup()
    const fetchMock = stubSettingsFetch({
      onOtherCall: (url, init) => {
        if (url.includes('/api/v1/youtube/api-key') && init?.method === 'PUT') {
          return { ok: true, json: async () => ({ configured: true }) }
        }
        return undefined
      },
    })

    renderPage()

    await waitFor(() => {
      expect(screen.getByLabelText('Assistant name')).toHaveValue('Chintu')
    })

    await user.type(screen.getByLabelText('YouTube Data API key'), 'super-secret-key')
    await user.click(screen.getByRole('button', { name: 'Save YouTube key' }))

    await waitFor(() => {
      expect(screen.getByText('API key saved.')).toBeInTheDocument()
    })

    const putCall = findCall(
      fetchMock,
      (url, init) => url.includes('/api/v1/youtube/api-key') && init?.method === 'PUT',
    )
    expect(JSON.parse(putCall[1].body as string)).toEqual({ api_key: 'super-secret-key' })
    expect(screen.getByLabelText('YouTube Data API key')).toHaveValue('')
  })

  it('clears a configured YouTube Data API key', async () => {
    const user = userEvent.setup()
    const fetchMock = stubSettingsFetch({
      onOtherCall: (url, init) => {
        if (url.includes('/api/v1/youtube/api-key') && init?.method === 'DELETE') {
          return { ok: true, json: async () => ({ configured: false }) }
        }
        return undefined
      },
    })

    renderPage()

    await waitFor(() => {
      expect(screen.getByLabelText('Assistant name')).toHaveValue('Chintu')
    })

    await user.click(screen.getByRole('button', { name: 'Clear YouTube key' }))

    await waitFor(() => {
      expect(screen.getByText('API key cleared.')).toBeInTheDocument()
    })

    findCall(
      fetchMock,
      (url, init) => url.includes('/api/v1/youtube/api-key') && init?.method === 'DELETE',
    )
  })

  it('shows an error message when saving the YouTube API key fails', async () => {
    const user = userEvent.setup()
    stubSettingsFetch({
      onOtherCall: (url, init) => {
        if (url.includes('/api/v1/youtube/api-key') && init?.method === 'PUT') {
          return { ok: false, status: 503, json: async () => ({}) }
        }
        return undefined
      },
    })

    renderPage()

    await waitFor(() => {
      expect(screen.getByLabelText('Assistant name')).toHaveValue('Chintu')
    })

    await user.type(screen.getByLabelText('YouTube Data API key'), 'super-secret-key')
    await user.click(screen.getByRole('button', { name: 'Save YouTube key' }))

    await waitFor(() => {
      expect(screen.getByText('Could not save the API key.')).toBeInTheDocument()
    })
  })

  it('loads the fetched dashboard layout into the editor', async () => {
    stubSettingsFetch({
      getSettings: {
        ...baseSettings,
        dashboard_layout: DEFAULT_DASHBOARD_LAYOUT.map((item) =>
          item.id === 'weather' ? { ...item, visible: false } : item,
        ),
      },
    })

    renderPage()

    expect(await screen.findByRole('button', { name: 'Show Weather' })).toBeInTheDocument()
  })

  it('saves a toggled widget visibility as part of the normal save flow', async () => {
    const user = userEvent.setup()
    const fetchMock = stubSettingsFetch({
      patchSettings: {
        ...baseSettings,
        dashboard_layout: DEFAULT_DASHBOARD_LAYOUT.map((item) =>
          item.id === 'weather' ? { ...item, visible: false } : item,
        ),
      },
    })

    renderPage()

    await waitFor(() => {
      expect(screen.getByLabelText('Assistant name')).toHaveValue('Chintu')
    })

    await user.click(screen.getByRole('button', { name: 'Hide Weather' }))
    await user.click(screen.getByRole('button', { name: 'Save' }))

    await waitFor(() => {
      expect(screen.getByText('Saved.')).toBeInTheDocument()
    })

    const [, requestInit] = findPatchCall(fetchMock)
    const body = JSON.parse(requestInit.body as string) as { dashboard_layout: unknown[] }
    expect(body.dashboard_layout).toContainEqual({ id: 'weather', visible: false })
  })
})
