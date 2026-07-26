import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { CalendarWidget } from '../../components/dashboard/CalendarWidget'
import type { CalendarEventResponse } from '../../api/calendar'

function jsonResponse(data: unknown, ok = true, status = ok ? 200 : 503) {
  return { ok, status, json: async () => data }
}

function event(overrides: Partial<CalendarEventResponse> = {}): CalendarEventResponse {
  return {
    uid: 'e1',
    title: 'Design review',
    start: '2026-02-01T14:00:00Z',
    end: '2026-02-01T15:00:00Z',
    all_day: false,
    location: null,
    description: null,
    ...overrides,
  }
}

describe('CalendarWidget', () => {
  afterEach(() => {
    vi.unstubAllGlobals()
  })

  it('renders the title', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(jsonResponse({ events: [] })))

    render(<CalendarWidget />)

    expect(screen.getByRole('heading', { level: 2, name: 'Calendar' })).toBeInTheDocument()
  })

  it('shows an unconfigured hint when no calendar feed is configured (503)', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue(jsonResponse({ detail: 'not configured' }, false)),
    )

    render(<CalendarWidget />)

    await waitFor(() => {
      expect(screen.getByText(/isn't connected yet/)).toBeInTheDocument()
    })
  })

  it('shows an empty state when there are no upcoming events', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(jsonResponse({ events: [] })))

    render(<CalendarWidget />)

    await waitFor(() => {
      expect(screen.getByText('No upcoming events.')).toBeInTheDocument()
    })
  })

  it('lists fetched events', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue(jsonResponse({ events: [event({ title: 'Design review' })] })),
    )

    render(<CalendarWidget />)

    await waitFor(() => {
      expect(screen.getByText('Design review')).toBeInTheDocument()
    })
  })

  it('shows the event location alongside its time', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue(
        jsonResponse({ events: [event({ title: 'Design review', location: 'Room 1' })] }),
      ),
    )

    render(<CalendarWidget />)

    await waitFor(() => {
      expect(screen.getByText(/Room 1/)).toBeInTheDocument()
    })
  })

  it('shows a generic error message when the fetch fails outright', async () => {
    vi.stubGlobal('fetch', vi.fn().mockRejectedValue(new Error('network error')))

    render(<CalendarWidget />)

    await waitFor(() => {
      expect(screen.getByText('Could not load calendar events.')).toBeInTheDocument()
    })
  })

  it('creates a reminder for an event via "Remind me"', async () => {
    const user = userEvent.setup()
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(jsonResponse({ events: [event({ title: 'Design review' })] }))
      .mockResolvedValueOnce(
        jsonResponse({
          id: 1,
          title: 'Design review',
          description: null,
          remind_at: '2026-02-01T14:00:00Z',
          completed: false,
          fired_at: null,
          created_at: '2026-01-01T00:00:00Z',
          updated_at: '2026-01-01T00:00:00Z',
        }),
      )
    vi.stubGlobal('fetch', fetchMock)

    render(<CalendarWidget />)
    await waitFor(() => expect(screen.getByText('Design review')).toBeInTheDocument())

    await user.click(screen.getByRole('button', { name: "Remind me about 'Design review'" }))

    await waitFor(() => {
      expect(screen.getByText('Reminder set')).toBeInTheDocument()
    })
    const postCall = fetchMock.mock.calls.find(
      (call: unknown[]) => (call[1] as RequestInit | undefined)?.method === 'POST',
    )
    expect(postCall).toBeDefined()
    expect(postCall![0]).toBe('http://localhost:8000/api/v1/reminders')
    const body = JSON.parse((postCall![1] as RequestInit).body as string)
    expect(body).toEqual({ title: 'Design review', remind_at: '2026-02-01T14:00:00Z' })
  })

  it('shows an error when creating a reminder fails', async () => {
    const user = userEvent.setup()
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(jsonResponse({ events: [event({ title: 'Design review' })] }))
      .mockResolvedValueOnce(jsonResponse({ detail: 'boom' }, false, 500))
    vi.stubGlobal('fetch', fetchMock)

    render(<CalendarWidget />)
    await waitFor(() => expect(screen.getByText('Design review')).toBeInTheDocument())

    await user.click(screen.getByRole('button', { name: "Remind me about 'Design review'" }))

    await waitFor(() => {
      expect(screen.getByText("Couldn't set a reminder.")).toBeInTheDocument()
    })
  })
})
