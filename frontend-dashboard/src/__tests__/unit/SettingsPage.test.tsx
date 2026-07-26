import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { SettingsPage } from '../../routes/SettingsPage'
import type { SettingsResponse } from '../../api/settings'
import { AppearanceProvider } from '../../theme/AppearanceProvider'
import { ThemeProvider } from '../../theme/ThemeProvider'

function renderPage() {
  return render(
    <ThemeProvider>
      <AppearanceProvider>
        <MemoryRouter>
          <SettingsPage />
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
}

function okResponse(data: SettingsResponse) {
  return { ok: true, json: async () => data }
}

describe('SettingsPage', () => {
  beforeEach(() => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(okResponse(baseSettings)))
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
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(okResponse(baseSettings))
      .mockResolvedValueOnce(okResponse({ ...baseSettings, app_name: 'Jarvis' }))
    vi.stubGlobal('fetch', fetchMock)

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

    expect(fetchMock.mock.calls).toHaveLength(2)
    const [, requestInit] = fetchMock.mock.calls[1] as [string, RequestInit]
    expect(requestInit.method).toBe('PATCH')
    expect(JSON.parse(requestInit.body as string)).toEqual({
      app_name: 'Jarvis',
      default_theme: 'system',
      wake_word_model: 'hey_jarvis',
      wake_word_sensitivity: 0.5,
      wake_word_enabled: true,
      stt_enabled: true,
      stt_model: 'tiny.en',
      default_language: 'en-US',
      tts_enabled: true,
      tts_voice: 'en_US-lessac-low',
      google_calendar_ics_url: null,
      photo_frame_enabled: true,
      weather_location: null,
      news_feed_url: null,
    })
  })

  it('saves an edited theme selection', async () => {
    const user = userEvent.setup()
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(okResponse(baseSettings))
      .mockResolvedValueOnce(okResponse({ ...baseSettings, default_theme: 'dark' }))
    vi.stubGlobal('fetch', fetchMock)

    renderPage()

    await waitFor(() => {
      expect(screen.getByLabelText('Theme')).toHaveValue('system')
    })

    await user.selectOptions(screen.getByLabelText('Theme'), 'dark')
    await user.click(screen.getByRole('button', { name: 'Save' }))

    await waitFor(() => {
      expect(screen.getByText('Saved.')).toBeInTheDocument()
    })

    const [, requestInit] = fetchMock.mock.calls[1] as [string, RequestInit]
    expect(JSON.parse(requestInit.body as string)).toMatchObject({ default_theme: 'dark' })
  })

  it('saves a changed wake word selection', async () => {
    const user = userEvent.setup()
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(okResponse(baseSettings))
      .mockResolvedValueOnce(okResponse({ ...baseSettings, wake_word_model: 'alexa' }))
    vi.stubGlobal('fetch', fetchMock)

    renderPage()

    await waitFor(() => {
      expect(screen.getByLabelText('Wake word')).toHaveValue('hey_jarvis')
    })

    await user.selectOptions(screen.getByLabelText('Wake word'), 'alexa')
    await user.click(screen.getByRole('button', { name: 'Save' }))

    await waitFor(() => {
      expect(screen.getByText('Saved.')).toBeInTheDocument()
    })

    const [, requestInit] = fetchMock.mock.calls[1] as [string, RequestInit]
    expect(JSON.parse(requestInit.body as string)).toMatchObject({ wake_word_model: 'alexa' })
  })

  it('saves an adjusted wake word sensitivity', async () => {
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(okResponse(baseSettings))
      .mockResolvedValueOnce(okResponse({ ...baseSettings, wake_word_sensitivity: 0.8 }))
    vi.stubGlobal('fetch', fetchMock)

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

    const [, requestInit] = fetchMock.mock.calls[1] as [string, RequestInit]
    expect(JSON.parse(requestInit.body as string)).toMatchObject({ wake_word_sensitivity: 0.8 })
  })

  it('saves a switch to push-to-talk-only listening mode', async () => {
    const user = userEvent.setup()
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(okResponse(baseSettings))
      .mockResolvedValueOnce(okResponse({ ...baseSettings, wake_word_enabled: false }))
    vi.stubGlobal('fetch', fetchMock)

    renderPage()

    await waitFor(() => {
      expect(screen.getByLabelText('Listening mode')).toHaveValue('true')
    })

    await user.selectOptions(screen.getByLabelText('Listening mode'), 'false')
    await user.click(screen.getByRole('button', { name: 'Save' }))

    await waitFor(() => {
      expect(screen.getByText('Saved.')).toBeInTheDocument()
    })

    const [, requestInit] = fetchMock.mock.calls[1] as [string, RequestInit]
    expect(JSON.parse(requestInit.body as string)).toMatchObject({ wake_word_enabled: false })
  })

  it('saves a changed speech-to-text model and language', async () => {
    const user = userEvent.setup()
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(okResponse(baseSettings))
      .mockResolvedValueOnce(
        okResponse({ ...baseSettings, stt_model: 'base', default_language: 'hi-IN' }),
      )
    vi.stubGlobal('fetch', fetchMock)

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

    const [, requestInit] = fetchMock.mock.calls[1] as [string, RequestInit]
    expect(JSON.parse(requestInit.body as string)).toMatchObject({
      stt_model: 'base',
      default_language: 'hi-IN',
    })
  })

  it('saves a changed TTS voice', async () => {
    const user = userEvent.setup()
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(okResponse(baseSettings))
      .mockResolvedValueOnce(okResponse({ ...baseSettings, tts_voice: 'en_US-amy-medium' }))
    vi.stubGlobal('fetch', fetchMock)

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

    const [, requestInit] = fetchMock.mock.calls[1] as [string, RequestInit]
    expect(JSON.parse(requestInit.body as string)).toMatchObject({ tts_voice: 'en_US-amy-medium' })
  })

  it('populates the calendar section with the fetched settings', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue(
        okResponse({
          ...baseSettings,
          google_calendar_ics_url: 'https://calendar.google.com/calendar/ical/secret.ics',
        }),
      ),
    )

    renderPage()

    await waitFor(() => {
      expect(screen.getByLabelText('Google Calendar iCal address')).toHaveValue(
        'https://calendar.google.com/calendar/ical/secret.ics',
      )
    })
  })

  it('saves a newly-entered calendar feed URL', async () => {
    const user = userEvent.setup()
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(okResponse(baseSettings))
      .mockResolvedValueOnce(
        okResponse({
          ...baseSettings,
          google_calendar_ics_url: 'https://calendar.google.com/calendar/ical/secret.ics',
        }),
      )
    vi.stubGlobal('fetch', fetchMock)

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

    const [, requestInit] = fetchMock.mock.calls[1] as [string, RequestInit]
    expect(JSON.parse(requestInit.body as string)).toMatchObject({
      google_calendar_ics_url: 'https://calendar.google.com/calendar/ical/secret.ics',
    })
  })

  it('clears the calendar feed URL by saving a blank field as null', async () => {
    const user = userEvent.setup()
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(
        okResponse({ ...baseSettings, google_calendar_ics_url: 'https://example.com/cal.ics' }),
      )
      .mockResolvedValueOnce(okResponse({ ...baseSettings, google_calendar_ics_url: null }))
    vi.stubGlobal('fetch', fetchMock)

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

    const [, requestInit] = fetchMock.mock.calls[1] as [string, RequestInit]
    expect(JSON.parse(requestInit.body as string)).toMatchObject({
      google_calendar_ics_url: null,
    })
  })

  it('populates the weather location field with the fetched settings', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue(okResponse({ ...baseSettings, weather_location: 'London,GB' })),
    )

    renderPage()

    await waitFor(() => {
      expect(screen.getByLabelText('Weather location')).toHaveValue('London,GB')
    })
  })

  it('saves a newly-entered weather location', async () => {
    const user = userEvent.setup()
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(okResponse(baseSettings))
      .mockResolvedValueOnce(okResponse({ ...baseSettings, weather_location: 'Paris,FR' }))
    vi.stubGlobal('fetch', fetchMock)

    renderPage()

    await waitFor(() => {
      expect(screen.getByLabelText('Assistant name')).toHaveValue('Chintu')
    })

    await user.type(screen.getByLabelText('Weather location'), 'Paris,FR')
    await user.click(screen.getByRole('button', { name: 'Save' }))

    await waitFor(() => {
      expect(screen.getByText('Saved.')).toBeInTheDocument()
    })

    const [, requestInit] = fetchMock.mock.calls[1] as [string, RequestInit]
    expect(JSON.parse(requestInit.body as string)).toMatchObject({
      weather_location: 'Paris,FR',
    })
  })

  it('clears the weather location by saving a blank field as null', async () => {
    const user = userEvent.setup()
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(okResponse({ ...baseSettings, weather_location: 'London,GB' }))
      .mockResolvedValueOnce(okResponse({ ...baseSettings, weather_location: null }))
    vi.stubGlobal('fetch', fetchMock)

    renderPage()

    await waitFor(() => {
      expect(screen.getByLabelText('Weather location')).toHaveValue('London,GB')
    })

    await user.clear(screen.getByLabelText('Weather location'))
    await user.click(screen.getByRole('button', { name: 'Save' }))

    await waitFor(() => {
      expect(screen.getByText('Saved.')).toBeInTheDocument()
    })

    const [, requestInit] = fetchMock.mock.calls[1] as [string, RequestInit]
    expect(JSON.parse(requestInit.body as string)).toMatchObject({ weather_location: null })
  })

  it('populates the news feed URL field with the fetched settings', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue(
        okResponse({ ...baseSettings, news_feed_url: 'https://example.com/feed.xml' }),
      ),
    )

    renderPage()

    await waitFor(() => {
      expect(screen.getByLabelText('News feed URL')).toHaveValue('https://example.com/feed.xml')
    })
  })

  it('saves a newly-entered news feed URL', async () => {
    const user = userEvent.setup()
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(okResponse(baseSettings))
      .mockResolvedValueOnce(
        okResponse({ ...baseSettings, news_feed_url: 'https://example.com/feed.xml' }),
      )
    vi.stubGlobal('fetch', fetchMock)

    renderPage()

    await waitFor(() => {
      expect(screen.getByLabelText('Assistant name')).toHaveValue('Chintu')
    })

    await user.type(screen.getByLabelText('News feed URL'), 'https://example.com/feed.xml')
    await user.click(screen.getByRole('button', { name: 'Save' }))

    await waitFor(() => {
      expect(screen.getByText('Saved.')).toBeInTheDocument()
    })

    const [, requestInit] = fetchMock.mock.calls[1] as [string, RequestInit]
    expect(JSON.parse(requestInit.body as string)).toMatchObject({
      news_feed_url: 'https://example.com/feed.xml',
    })
  })

  it('clears the news feed URL by saving a blank field as null', async () => {
    const user = userEvent.setup()
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(
        okResponse({ ...baseSettings, news_feed_url: 'https://example.com/feed.xml' }),
      )
      .mockResolvedValueOnce(okResponse({ ...baseSettings, news_feed_url: null }))
    vi.stubGlobal('fetch', fetchMock)

    renderPage()

    await waitFor(() => {
      expect(screen.getByLabelText('News feed URL')).toHaveValue('https://example.com/feed.xml')
    })

    await user.clear(screen.getByLabelText('News feed URL'))
    await user.click(screen.getByRole('button', { name: 'Save' }))

    await waitFor(() => {
      expect(screen.getByText('Saved.')).toBeInTheDocument()
    })

    const [, requestInit] = fetchMock.mock.calls[1] as [string, RequestInit]
    expect(JSON.parse(requestInit.body as string)).toMatchObject({ news_feed_url: null })
  })

  it('saves a new OpenWeatherMap API key via its own endpoint, not the settings PATCH', async () => {
    const user = userEvent.setup()
    const fetchMock = vi.fn().mockImplementation((url: string, init?: RequestInit) => {
      if (url.includes('/api/v1/weather/api-key') && init?.method === 'PUT') {
        return Promise.resolve({ ok: true, json: async () => ({ configured: true }) })
      }
      return Promise.resolve(okResponse(baseSettings))
    })
    vi.stubGlobal('fetch', fetchMock)

    renderPage()

    await waitFor(() => {
      expect(screen.getByLabelText('Assistant name')).toHaveValue('Chintu')
    })

    await user.type(screen.getByLabelText('OpenWeatherMap API key'), 'super-secret-key')
    await user.click(screen.getByRole('button', { name: 'Save key' }))

    await waitFor(() => {
      expect(screen.getByText('API key saved.')).toBeInTheDocument()
    })

    const putCall = fetchMock.mock.calls.find(
      ([, init]) => (init as RequestInit | undefined)?.method === 'PUT',
    ) as [string, RequestInit]
    expect(putCall[0]).toContain('/api/v1/weather/api-key')
    expect(JSON.parse(putCall[1].body as string)).toEqual({ api_key: 'super-secret-key' })
    // The typed key is cleared from the input immediately after saving —
    // there is nothing to redisplay, since GET /api/v1/settings never
    // echoes a Secret back (see docs/architecture/06_SECURITY.md).
    expect(screen.getByLabelText('OpenWeatherMap API key')).toHaveValue('')
  })

  it('clears a configured OpenWeatherMap API key', async () => {
    const user = userEvent.setup()
    const fetchMock = vi.fn().mockImplementation((url: string, init?: RequestInit) => {
      if (url.includes('/api/v1/weather/api-key') && init?.method === 'DELETE') {
        return Promise.resolve({ ok: true, json: async () => ({ configured: false }) })
      }
      return Promise.resolve(okResponse(baseSettings))
    })
    vi.stubGlobal('fetch', fetchMock)

    renderPage()

    await waitFor(() => {
      expect(screen.getByLabelText('Assistant name')).toHaveValue('Chintu')
    })

    await user.click(screen.getByRole('button', { name: 'Clear key' }))

    await waitFor(() => {
      expect(screen.getByText('API key cleared.')).toBeInTheDocument()
    })

    const deleteCall = fetchMock.mock.calls.find(
      ([, init]) => (init as RequestInit | undefined)?.method === 'DELETE',
    ) as [string, RequestInit]
    expect(deleteCall[0]).toContain('/api/v1/weather/api-key')
  })

  it('shows an error message when saving the API key fails', async () => {
    const user = userEvent.setup()
    const fetchMock = vi.fn().mockImplementation((url: string, init?: RequestInit) => {
      if (url.includes('/api/v1/weather/api-key') && init?.method === 'PUT') {
        return Promise.resolve({ ok: false, status: 503, json: async () => ({}) })
      }
      return Promise.resolve(okResponse(baseSettings))
    })
    vi.stubGlobal('fetch', fetchMock)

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
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(okResponse(baseSettings))
      .mockResolvedValueOnce(okResponse({ ...baseSettings, photo_frame_enabled: false }))
    vi.stubGlobal('fetch', fetchMock)

    renderPage()

    await waitFor(() => {
      expect(screen.getByLabelText('Photo Frame panel')).toHaveValue('true')
    })

    await user.selectOptions(screen.getByLabelText('Photo Frame panel'), 'false')
    await user.click(screen.getByRole('button', { name: 'Save' }))

    await waitFor(() => {
      expect(screen.getByText('Saved.')).toBeInTheDocument()
    })

    const [, requestInit] = fetchMock.mock.calls[1] as [string, RequestInit]
    expect(JSON.parse(requestInit.body as string)).toMatchObject({ photo_frame_enabled: false })
  })

  it('applies an appearance change immediately, without needing Save', async () => {
    const user = userEvent.setup()

    renderPage()

    await waitFor(() => {
      expect(screen.getByLabelText('Color theme')).toHaveValue('Aurora Violet')
    })

    await user.selectOptions(screen.getByLabelText('Color theme'), 'Sunset Amber')

    expect(screen.getByLabelText('Color theme')).toHaveValue('Sunset Amber')
    // No network call was made for a purely-local appearance preference.
    expect(vi.mocked(fetch).mock.calls).toHaveLength(1)
  })

  it('shows an error message when saving fails, without losing the typed draft', async () => {
    const user = userEvent.setup()
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(okResponse(baseSettings))
      .mockRejectedValueOnce(new Error('network error'))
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
})
