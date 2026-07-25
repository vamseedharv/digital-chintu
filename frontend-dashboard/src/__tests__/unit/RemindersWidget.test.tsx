import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { RemindersWidget } from '../../components/dashboard/RemindersWidget'
import type { ReminderResponse } from '../../api/reminders'

function jsonResponse(data: unknown, ok = true) {
  return { ok, status: ok ? 200 : 422, json: async () => data }
}

function reminder(overrides: Partial<ReminderResponse> = {}): ReminderResponse {
  return {
    id: 1,
    title: 'Buy milk',
    description: null,
    remind_at: '2026-01-01T09:00:00Z',
    completed: false,
    fired_at: null,
    created_at: '2026-01-01T00:00:00Z',
    updated_at: '2026-01-01T00:00:00Z',
    ...overrides,
  }
}

describe('RemindersWidget', () => {
  afterEach(() => {
    vi.unstubAllGlobals()
  })

  beforeEach(() => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(jsonResponse({ reminders: [] })))
  })

  it('renders the title and an add form', () => {
    render(<RemindersWidget />)

    expect(screen.getByRole('heading', { level: 2, name: 'Reminders' })).toBeInTheDocument()
    expect(screen.getByLabelText('Reminder title')).toBeInTheDocument()
    expect(screen.getByLabelText('Remind me at')).toBeInTheDocument()
  })

  it('shows an empty state when there are no reminders', async () => {
    render(<RemindersWidget />)

    await waitFor(() => {
      expect(screen.getByText('No upcoming reminders.')).toBeInTheDocument()
    })
  })

  it('lists fetched reminders', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue(jsonResponse({ reminders: [reminder({ title: 'Buy milk' })] })),
    )

    render(<RemindersWidget />)

    await waitFor(() => {
      expect(screen.getByText('Buy milk')).toBeInTheDocument()
    })
  })

  it('shows a "Notified" badge for a reminder that has already fired', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue(
        jsonResponse({
          reminders: [reminder({ title: 'Buy milk', fired_at: '2026-01-01T09:00:05Z' })],
        }),
      ),
    )

    render(<RemindersWidget />)

    await waitFor(() => {
      expect(screen.getByText('Notified')).toBeInTheDocument()
    })
  })

  it('does not show a "Notified" badge for a reminder that has not fired', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue(jsonResponse({ reminders: [reminder({ fired_at: null })] })),
    )

    render(<RemindersWidget />)

    await waitFor(() => {
      expect(screen.getByText('Buy milk')).toBeInTheDocument()
    })
    expect(screen.queryByText('Notified')).not.toBeInTheDocument()
  })

  it('submits a new reminder', async () => {
    const user = userEvent.setup()
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(jsonResponse({ reminders: [] }))
      .mockResolvedValueOnce(jsonResponse(reminder({ title: 'Buy milk' }), true))
      .mockResolvedValueOnce(jsonResponse({ reminders: [reminder({ title: 'Buy milk' })] }))
    vi.stubGlobal('fetch', fetchMock)

    render(<RemindersWidget />)
    await waitFor(() => expect(screen.getByText('No upcoming reminders.')).toBeInTheDocument())

    await user.type(screen.getByLabelText('Reminder title'), 'Buy milk')
    await user.click(screen.getByRole('button', { name: 'Add' }))

    await waitFor(() => {
      expect(screen.getByText('Buy milk')).toBeInTheDocument()
    })
    const postCall = fetchMock.mock.calls.find(
      (call: unknown[]) => (call[1] as RequestInit | undefined)?.method === 'POST',
    )
    expect(postCall).toBeDefined()
    const body = JSON.parse((postCall![1] as RequestInit).body as string)
    expect(body.title).toBe('Buy milk')
  })

  it('does not submit a blank title', async () => {
    const fetchMock = vi.fn().mockResolvedValue(jsonResponse({ reminders: [] }))
    vi.stubGlobal('fetch', fetchMock)

    render(<RemindersWidget />)

    await waitFor(() => expect(fetchMock).toHaveBeenCalledTimes(1))
    expect(screen.getByRole('button', { name: 'Add' })).toBeDisabled()
  })

  it('marks a reminder complete via the checkbox', async () => {
    const user = userEvent.setup()
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(jsonResponse({ reminders: [reminder({ title: 'Buy milk' })] }))
      .mockResolvedValueOnce(jsonResponse(reminder({ title: 'Buy milk', completed: true })))
      .mockResolvedValueOnce(
        jsonResponse({ reminders: [reminder({ title: 'Buy milk', completed: true })] }),
      )
    vi.stubGlobal('fetch', fetchMock)

    render(<RemindersWidget />)
    await waitFor(() => expect(screen.getByText('Buy milk')).toBeInTheDocument())

    await user.click(screen.getByLabelText("Mark 'Buy milk' as complete"))

    const patchCall = await vi.waitFor(() => {
      const call = fetchMock.mock.calls.find(
        (candidate: unknown[]) => (candidate[1] as RequestInit | undefined)?.method === 'PATCH',
      )
      if (!call) throw new Error('no PATCH call yet')
      return call
    })
    const body = JSON.parse((patchCall[1] as RequestInit).body as string)
    expect(body).toEqual({ completed: true })
  })

  it('deletes a reminder', async () => {
    const user = userEvent.setup()
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(jsonResponse({ reminders: [reminder({ title: 'Buy milk' })] }))
      .mockResolvedValueOnce({ ok: true, status: 204, json: async () => undefined })
      .mockResolvedValueOnce(jsonResponse({ reminders: [] }))
    vi.stubGlobal('fetch', fetchMock)

    render(<RemindersWidget />)
    await waitFor(() => expect(screen.getByText('Buy milk')).toBeInTheDocument())

    await user.click(screen.getByLabelText("Delete 'Buy milk'"))

    await waitFor(() => {
      expect(screen.getByText('No upcoming reminders.')).toBeInTheDocument()
    })
  })

  it('edits a reminder title inline', async () => {
    const user = userEvent.setup()
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(jsonResponse({ reminders: [reminder({ title: 'Buy milk' })] }))
      .mockResolvedValueOnce(jsonResponse(reminder({ title: 'Buy oat milk' })))
      .mockResolvedValueOnce(jsonResponse({ reminders: [reminder({ title: 'Buy oat milk' })] }))
    vi.stubGlobal('fetch', fetchMock)

    render(<RemindersWidget />)
    await waitFor(() => expect(screen.getByText('Buy milk')).toBeInTheDocument())

    await user.click(screen.getByLabelText("Edit 'Buy milk'"))
    const titleInput = screen.getByLabelText('Edit reminder title')
    await user.clear(titleInput)
    await user.type(titleInput, 'Buy oat milk')
    await user.click(screen.getByRole('button', { name: 'Save' }))

    await waitFor(() => {
      expect(screen.getByText('Buy oat milk')).toBeInTheDocument()
    })
  })

  it('shows an error message when reminders fail to load', async () => {
    vi.stubGlobal('fetch', vi.fn().mockRejectedValue(new Error('network error')))

    render(<RemindersWidget />)

    await waitFor(() => {
      expect(screen.getByText('Could not load reminders.')).toBeInTheDocument()
    })
  })
})
