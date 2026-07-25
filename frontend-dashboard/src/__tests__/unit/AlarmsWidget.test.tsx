import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { AlarmsWidget } from '../../components/dashboard/AlarmsWidget'

function jsonResponse(data: unknown, ok = true) {
  return { ok, status: ok ? 200 : 422, json: async () => data }
}

const ALARM = {
  id: 1,
  label: 'Wake up',
  time_of_day: '07:00:00',
  days_of_week: ['monday', 'wednesday', 'friday'],
  enabled: true,
  last_fired_at: null,
  created_at: '2026-01-01T00:00:00Z',
  updated_at: '2026-01-01T00:00:00Z',
}

describe('AlarmsWidget', () => {
  afterEach(() => {
    vi.unstubAllGlobals()
  })

  it('renders the heading and an empty state when no alarms exist', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(jsonResponse({ alarms: [] })))

    render(<AlarmsWidget />)

    expect(screen.getByRole('heading', { level: 2, name: 'Alarms' })).toBeInTheDocument()
    await waitFor(() => {
      expect(screen.getByText('No alarms set.')).toBeInTheDocument()
    })
  })

  it('shows a load error when fetching alarms fails', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(jsonResponse({}, false)))

    render(<AlarmsWidget />)

    await waitFor(() => {
      expect(screen.getByText('Could not load alarms.')).toBeInTheDocument()
    })
  })

  it('lists an existing alarm with its label, time, and days', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(jsonResponse({ alarms: [ALARM] })))

    render(<AlarmsWidget />)

    await waitFor(() => {
      expect(screen.getByText('Wake up — 07:00')).toBeInTheDocument()
    })
    expect(screen.getByText('Mon, Wed, Fri')).toBeInTheDocument()
  })

  it('disables the add button until a label and at least one day are chosen', async () => {
    const user = userEvent.setup()
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(jsonResponse({ alarms: [] })))

    render(<AlarmsWidget />)
    await waitFor(() => screen.getByText('No alarms set.'))

    const addButton = screen.getByRole('button', { name: 'Add' })
    expect(addButton).toBeDisabled()

    await user.type(screen.getByPlaceholderText('What is this alarm for?'), 'Wake up')
    expect(addButton).toBeDisabled() // no day selected yet

    await user.click(screen.getByRole('button', { name: 'Monday' }))
    expect(addButton).toBeEnabled()
  })

  it('creates a new alarm with the selected days', async () => {
    const user = userEvent.setup()
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(jsonResponse({ alarms: [] }))
      .mockResolvedValueOnce(jsonResponse(ALARM))
      .mockResolvedValueOnce(jsonResponse({ alarms: [ALARM] }))
    vi.stubGlobal('fetch', fetchMock)

    render(<AlarmsWidget />)
    await waitFor(() => screen.getByText('No alarms set.'))

    await user.type(screen.getByPlaceholderText('What is this alarm for?'), 'Wake up')
    await user.click(screen.getByRole('button', { name: 'Monday' }))
    await user.click(screen.getByRole('button', { name: 'Add' }))

    await waitFor(() => {
      expect(screen.getByText('Wake up — 07:00')).toBeInTheDocument()
    })
    const createCall = fetchMock.mock.calls.find(([, init]) => init?.method === 'POST')
    expect(createCall).toBeDefined()
    const body = JSON.parse((createCall as [string, RequestInit])[1].body as string)
    expect(body).toEqual({ label: 'Wake up', time_of_day: '07:00', days_of_week: ['monday'] })
  })

  it('toggles an alarm enabled/disabled via the checkbox', async () => {
    const user = userEvent.setup()
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(jsonResponse({ alarms: [ALARM] }))
      .mockResolvedValueOnce(jsonResponse({ ...ALARM, enabled: false }))
      .mockResolvedValueOnce(jsonResponse({ alarms: [{ ...ALARM, enabled: false }] }))
    vi.stubGlobal('fetch', fetchMock)

    render(<AlarmsWidget />)
    await waitFor(() => screen.getByText('Wake up — 07:00'))

    await user.click(screen.getByRole('checkbox', { name: "Toggle 'Wake up'" }))

    const patchCall = fetchMock.mock.calls.find(([, init]) => init?.method === 'PATCH')
    expect(patchCall).toBeDefined()
    const body = JSON.parse((patchCall as [string, RequestInit])[1].body as string)
    expect(body).toEqual({ enabled: false })
  })

  it('deletes an alarm', async () => {
    const user = userEvent.setup()
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(jsonResponse({ alarms: [ALARM] }))
      .mockResolvedValueOnce({ ok: true, status: 204, json: async () => ({}) })
      .mockResolvedValueOnce(jsonResponse({ alarms: [] }))
    vi.stubGlobal('fetch', fetchMock)

    render(<AlarmsWidget />)
    await waitFor(() => screen.getByText('Wake up — 07:00'))

    await user.click(screen.getByRole('button', { name: "Delete 'Wake up'" }))

    await waitFor(() => {
      expect(screen.getByText('No alarms set.')).toBeInTheDocument()
    })
  })
})
