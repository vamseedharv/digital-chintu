import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { HomeAssistantWidget } from '../../components/dashboard/HomeAssistantWidget'

function stubFetch(options: {
  available: boolean
  entities?: {
    entity_id: string
    domain: string
    friendly_name: string | null
    state: string
    last_changed: string
  }[]
}) {
  vi.stubGlobal(
    'fetch',
    vi.fn().mockImplementation((url: string) => {
      if (url.includes('/api/v1/plugins/home-assistant/status')) {
        return Promise.resolve({
          ok: true,
          json: async () => ({ available: options.available }),
        })
      }
      if (url.includes('/api/v1/plugins/home-assistant/entities')) {
        return Promise.resolve({
          ok: options.available,
          status: options.available ? 200 : 503,
          json: async () => ({ entities: options.entities ?? [] }),
        })
      }
      return Promise.resolve({ ok: true, json: async () => ({}) })
    }),
  )
}

describe('HomeAssistantWidget', () => {
  afterEach(() => {
    vi.unstubAllGlobals()
  })

  it('shows an unavailable hint when Home Assistant is not configured', async () => {
    stubFetch({ available: false })

    render(<HomeAssistantWidget />)

    await waitFor(() => {
      expect(screen.getByRole('alert')).toHaveTextContent(/isn't connected yet/)
    })
  })

  it('shows an empty message when no entities are returned', async () => {
    stubFetch({ available: true, entities: [] })

    render(<HomeAssistantWidget />)

    await waitFor(() => {
      expect(screen.getByText('No entities found.')).toBeInTheDocument()
    })
  })

  it('lists entities with their friendly name and state once loaded', async () => {
    stubFetch({
      available: true,
      entities: [
        {
          entity_id: 'sensor.temperature',
          domain: 'sensor',
          friendly_name: null,
          state: '21.5',
          last_changed: '2026-01-01T00:00:00Z',
        },
      ],
    })

    render(<HomeAssistantWidget />)

    await waitFor(() => {
      // No friendly_name — falls back to the raw entity_id.
      expect(screen.getByText('sensor.temperature')).toBeInTheDocument()
    })
    expect(screen.getByText('21.5')).toBeInTheDocument()
  })

  it('shows a toggle button for a light entity but not for a sensor', async () => {
    stubFetch({
      available: true,
      entities: [
        {
          entity_id: 'light.kitchen',
          domain: 'light',
          friendly_name: 'Kitchen Light',
          state: 'off',
          last_changed: '2026-01-01T00:00:00Z',
        },
        {
          entity_id: 'sensor.temperature',
          domain: 'sensor',
          friendly_name: null,
          state: '21.5',
          last_changed: '2026-01-01T00:00:00Z',
        },
      ],
    })

    render(<HomeAssistantWidget />)

    await waitFor(() => {
      expect(screen.getByRole('button', { name: "Toggle 'Kitchen Light'" })).toBeInTheDocument()
    })
    // A sensor is read-only — its state renders as plain text, no button.
    expect(screen.queryByRole('button', { name: /Toggle 'sensor.temperature'/ })).toBeNull()
  })

  it('shows a "Turn off all lights" button when at least one light entity exists', async () => {
    stubFetch({
      available: true,
      entities: [
        {
          entity_id: 'light.kitchen',
          domain: 'light',
          friendly_name: 'Kitchen Light',
          state: 'off',
          last_changed: '2026-01-01T00:00:00Z',
        },
      ],
    })

    render(<HomeAssistantWidget />)

    await waitFor(() => {
      expect(screen.getByRole('button', { name: 'Turn off all lights' })).toBeInTheDocument()
    })
  })

  it('hides the "Turn off all lights" button when there are no light entities', async () => {
    stubFetch({
      available: true,
      entities: [
        {
          entity_id: 'switch.fan',
          domain: 'switch',
          friendly_name: 'Fan',
          state: 'off',
          last_changed: '2026-01-01T00:00:00Z',
        },
      ],
    })

    render(<HomeAssistantWidget />)

    await waitFor(() => {
      expect(screen.getByText('Fan')).toBeInTheDocument()
    })
    expect(screen.queryByRole('button', { name: 'Turn off all lights' })).toBeNull()
  })

  it('calls the domain-wide turn_off endpoint when the button is clicked', async () => {
    const user = userEvent.setup()
    stubFetch({
      available: true,
      entities: [
        {
          entity_id: 'light.kitchen',
          domain: 'light',
          friendly_name: 'Kitchen Light',
          state: 'on',
          last_changed: '2026-01-01T00:00:00Z',
        },
      ],
    })

    render(<HomeAssistantWidget />)

    const button = await screen.findByRole('button', { name: 'Turn off all lights' })
    await user.click(button)

    await waitFor(() => {
      expect(vi.mocked(fetch)).toHaveBeenCalledWith(
        expect.stringContaining('/api/v1/plugins/home-assistant/services/light/turn_off'),
        expect.objectContaining({ method: 'POST' }),
      )
    })
  })
})
