import { render, screen, waitFor } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { WeatherWidget } from '../../components/dashboard/WeatherWidget'
import type { WeatherSnapshotResponse } from '../../api/weather'

function jsonResponse(data: unknown, ok = true, status = ok ? 200 : 503) {
  return { ok, status, json: async () => data }
}

function snapshot(overrides: Partial<WeatherSnapshotResponse> = {}): WeatherSnapshotResponse {
  return {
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
    forecast: [
      {
        at: '2026-02-01T15:00:00Z',
        temperature_c: 14,
        condition: 'Clouds',
        description: 'scattered clouds',
        icon: '03d',
      },
    ],
    ...overrides,
  }
}

describe('WeatherWidget', () => {
  afterEach(() => {
    vi.unstubAllGlobals()
  })

  it('renders the title', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(jsonResponse(snapshot())))

    render(<WeatherWidget />)

    expect(screen.getByRole('heading', { level: 2, name: 'Weather' })).toBeInTheDocument()
  })

  it('shows an unconfigured hint when weather is not configured (503)', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue(jsonResponse({ detail: 'not configured' }, false)),
    )

    render(<WeatherWidget />)

    await waitFor(() => {
      expect(screen.getByText(/isn't connected yet/)).toBeInTheDocument()
    })
  })

  it('shows the current temperature and description', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue(jsonResponse(snapshot({ current: snapshot().current }))),
    )

    render(<WeatherWidget />)

    await waitFor(() => {
      expect(screen.getByText('15°C')).toBeInTheDocument()
    })
    expect(screen.getByText('clear sky')).toBeInTheDocument()
  })

  it('shows feels-like, humidity, and wind details', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(jsonResponse(snapshot())))

    render(<WeatherWidget />)

    await waitFor(() => {
      expect(screen.getByText(/Feels like 14°/)).toBeInTheDocument()
    })
    expect(screen.getByText(/Humidity 50%/)).toBeInTheDocument()
    expect(screen.getByText(/Wind 2 m\/s/)).toBeInTheDocument()
  })

  it('shows forecast periods', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(jsonResponse(snapshot())))

    render(<WeatherWidget />)

    await waitFor(() => {
      expect(screen.getByText('14°')).toBeInTheDocument()
    })
  })

  it('shows a generic error message when the fetch fails outright', async () => {
    vi.stubGlobal('fetch', vi.fn().mockRejectedValue(new Error('network error')))

    render(<WeatherWidget />)

    await waitFor(() => {
      expect(screen.getByText('Could not load the weather.')).toBeInTheDocument()
    })
  })
})
