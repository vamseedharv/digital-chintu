import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { TodoWidget } from '../../components/dashboard/TodoWidget'
import type { TodoResponse } from '../../api/todos'

function jsonResponse(data: unknown, ok = true) {
  return { ok, status: ok ? 200 : 422, json: async () => data }
}

function todo(overrides: Partial<TodoResponse> = {}): TodoResponse {
  return {
    id: 1,
    title: 'Buy milk',
    description: null,
    due_at: null,
    completed: false,
    created_at: '2026-01-01T00:00:00Z',
    updated_at: '2026-01-01T00:00:00Z',
    ...overrides,
  }
}

describe('TodoWidget', () => {
  afterEach(() => {
    vi.unstubAllGlobals()
  })

  beforeEach(() => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(jsonResponse({ todos: [] })))
  })

  it('renders the title and an add form', () => {
    render(<TodoWidget />)

    expect(screen.getByRole('heading', { level: 2, name: 'To-do' })).toBeInTheDocument()
    expect(screen.getByLabelText('To-do title')).toBeInTheDocument()
    expect(screen.getByLabelText('Due (optional)')).toBeInTheDocument()
  })

  it('shows an empty state when there are no todos', async () => {
    render(<TodoWidget />)

    await waitFor(() => {
      expect(screen.getByText('No to-do items.')).toBeInTheDocument()
    })
  })

  it('lists fetched todos', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(jsonResponse({ todos: [todo({ title: 'Buy milk' })] })))

    render(<TodoWidget />)

    await waitFor(() => {
      expect(screen.getByText('Buy milk')).toBeInTheDocument()
    })
  })

  it('shows an "Overdue" badge for a past-due, incomplete todo', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue(
        jsonResponse({ todos: [todo({ title: 'Buy milk', due_at: '2020-01-01T09:00:00Z' })] }),
      ),
    )

    render(<TodoWidget />)

    await waitFor(() => {
      expect(screen.getByText('Overdue')).toBeInTheDocument()
    })
  })

  it('does not show an "Overdue" badge for a todo without a due date', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(jsonResponse({ todos: [todo({ due_at: null })] })))

    render(<TodoWidget />)

    await waitFor(() => {
      expect(screen.getByText('Buy milk')).toBeInTheDocument()
    })
    expect(screen.queryByText('Overdue')).not.toBeInTheDocument()
  })

  it('does not show an "Overdue" badge for a completed past-due todo', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue(
        jsonResponse({
          todos: [todo({ title: 'Buy milk', due_at: '2020-01-01T09:00:00Z', completed: true })],
        }),
      ),
    )

    render(<TodoWidget />)

    await waitFor(() => {
      expect(screen.getByText('Buy milk')).toBeInTheDocument()
    })
    expect(screen.queryByText('Overdue')).not.toBeInTheDocument()
  })

  it('submits a new todo without a due date', async () => {
    const user = userEvent.setup()
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(jsonResponse({ todos: [] }))
      .mockResolvedValueOnce(jsonResponse(todo({ title: 'Buy milk' }), true))
      .mockResolvedValueOnce(jsonResponse({ todos: [todo({ title: 'Buy milk' })] }))
    vi.stubGlobal('fetch', fetchMock)

    render(<TodoWidget />)
    await waitFor(() => expect(screen.getByText('No to-do items.')).toBeInTheDocument())

    await user.type(screen.getByLabelText('To-do title'), 'Buy milk')
    await user.click(screen.getByRole('button', { name: 'Add' }))

    await waitFor(() => {
      expect(screen.getByText('Buy milk')).toBeInTheDocument()
    })
    const postCall = fetchMock.mock.calls.find(
      (call: unknown[]) => (call[1] as RequestInit | undefined)?.method === 'POST',
    )
    expect(postCall).toBeDefined()
    const body = JSON.parse((postCall![1] as RequestInit).body as string)
    expect(body).toEqual({ title: 'Buy milk', due_at: null })
  })

  it('does not submit a blank title', async () => {
    const fetchMock = vi.fn().mockResolvedValue(jsonResponse({ todos: [] }))
    vi.stubGlobal('fetch', fetchMock)

    render(<TodoWidget />)

    await waitFor(() => expect(fetchMock).toHaveBeenCalledTimes(1))
    expect(screen.getByRole('button', { name: 'Add' })).toBeDisabled()
  })

  it('marks a todo complete via the checkbox', async () => {
    const user = userEvent.setup()
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(jsonResponse({ todos: [todo({ title: 'Buy milk' })] }))
      .mockResolvedValueOnce(jsonResponse(todo({ title: 'Buy milk', completed: true })))
      .mockResolvedValueOnce(jsonResponse({ todos: [todo({ title: 'Buy milk', completed: true })] }))
    vi.stubGlobal('fetch', fetchMock)

    render(<TodoWidget />)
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

  it('deletes a todo', async () => {
    const user = userEvent.setup()
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(jsonResponse({ todos: [todo({ title: 'Buy milk' })] }))
      .mockResolvedValueOnce({ ok: true, status: 204, json: async () => undefined })
      .mockResolvedValueOnce(jsonResponse({ todos: [] }))
    vi.stubGlobal('fetch', fetchMock)

    render(<TodoWidget />)
    await waitFor(() => expect(screen.getByText('Buy milk')).toBeInTheDocument())

    await user.click(screen.getByLabelText("Delete 'Buy milk'"))

    await waitFor(() => {
      expect(screen.getByText('No to-do items.')).toBeInTheDocument()
    })
  })

  it('edits a todo title inline', async () => {
    const user = userEvent.setup()
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(jsonResponse({ todos: [todo({ title: 'Buy milk' })] }))
      .mockResolvedValueOnce(jsonResponse(todo({ title: 'Buy oat milk' })))
      .mockResolvedValueOnce(jsonResponse({ todos: [todo({ title: 'Buy oat milk' })] }))
    vi.stubGlobal('fetch', fetchMock)

    render(<TodoWidget />)
    await waitFor(() => expect(screen.getByText('Buy milk')).toBeInTheDocument())

    await user.click(screen.getByLabelText("Edit 'Buy milk'"))
    const titleInput = screen.getByLabelText('Edit to-do title')
    await user.clear(titleInput)
    await user.type(titleInput, 'Buy oat milk')
    await user.click(screen.getByRole('button', { name: 'Save' }))

    await waitFor(() => {
      expect(screen.getByText('Buy oat milk')).toBeInTheDocument()
    })
  })

  it('shows an error message when todos fail to load', async () => {
    vi.stubGlobal('fetch', vi.fn().mockRejectedValue(new Error('network error')))

    render(<TodoWidget />)

    await waitFor(() => {
      expect(screen.getByText('Could not load to-do items.')).toBeInTheDocument()
    })
  })
})
