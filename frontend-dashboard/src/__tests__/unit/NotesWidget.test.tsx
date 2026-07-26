import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { NotesWidget } from '../../components/dashboard/NotesWidget'
import type { NoteResponse } from '../../api/notes'

function jsonResponse(data: unknown, ok = true) {
  return { ok, status: ok ? 200 : 422, json: async () => data }
}

function note(overrides: Partial<NoteResponse> = {}): NoteResponse {
  return {
    id: 1,
    title: 'Groceries',
    body: 'Milk, eggs, bread',
    created_at: '2026-01-01T00:00:00Z',
    updated_at: '2026-01-01T00:00:00Z',
    ...overrides,
  }
}

describe('NotesWidget', () => {
  afterEach(() => {
    vi.unstubAllGlobals()
  })

  beforeEach(() => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(jsonResponse({ notes: [] })))
  })

  it('renders the title and an add form', () => {
    render(<NotesWidget />)

    expect(screen.getByRole('heading', { level: 2, name: 'Notes' })).toBeInTheDocument()
    expect(screen.getByLabelText('Note title')).toBeInTheDocument()
    expect(screen.getByLabelText('Note body')).toBeInTheDocument()
    expect(screen.getByLabelText('Search notes')).toBeInTheDocument()
  })

  it('shows an empty state when there are no notes', async () => {
    render(<NotesWidget />)

    await waitFor(() => {
      expect(screen.getByText('No notes yet.')).toBeInTheDocument()
    })
  })

  it('lists fetched notes, showing the title and a body preview', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue(
        jsonResponse({ notes: [note({ title: 'Groceries', body: 'Milk, eggs, bread' })] }),
      ),
    )

    render(<NotesWidget />)

    await waitFor(() => {
      expect(screen.getByText('Groceries')).toBeInTheDocument()
    })
    expect(screen.getByText('Milk, eggs, bread')).toBeInTheDocument()
  })

  it('falls back to a body preview as the label for an untitled note', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue(jsonResponse({ notes: [note({ title: null, body: 'Call the dentist' })] })),
    )

    render(<NotesWidget />)

    await waitFor(() => {
      expect(screen.getByText('Call the dentist')).toBeInTheDocument()
    })
  })

  it('submits a new note without a title', async () => {
    const user = userEvent.setup()
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(jsonResponse({ notes: [] }))
      .mockResolvedValueOnce(jsonResponse(note({ title: null, body: 'Quick thought' }), true))
      .mockResolvedValueOnce(jsonResponse({ notes: [note({ title: null, body: 'Quick thought' })] }))
    vi.stubGlobal('fetch', fetchMock)

    render(<NotesWidget />)
    await waitFor(() => expect(screen.getByText('No notes yet.')).toBeInTheDocument())

    await user.type(screen.getByLabelText('Note body'), 'Quick thought')
    await user.click(screen.getByRole('button', { name: 'Add' }))

    await waitFor(() => {
      expect(screen.getByText('Quick thought')).toBeInTheDocument()
    })
    const postCall = fetchMock.mock.calls.find(
      (call: unknown[]) => (call[1] as RequestInit | undefined)?.method === 'POST',
    )
    expect(postCall).toBeDefined()
    const body = JSON.parse((postCall![1] as RequestInit).body as string)
    expect(body).toEqual({ title: null, body: 'Quick thought' })
  })

  it('does not submit a blank body', async () => {
    const fetchMock = vi.fn().mockResolvedValue(jsonResponse({ notes: [] }))
    vi.stubGlobal('fetch', fetchMock)

    render(<NotesWidget />)

    await waitFor(() => expect(fetchMock).toHaveBeenCalledTimes(1))
    expect(screen.getByRole('button', { name: 'Add' })).toBeDisabled()
  })

  it('searches notes by query, refetching with ?q= on every keystroke', async () => {
    // No debounce — a plain local-DB filter is cheap enough that the
    // widget just refetches on every change; the last keystroke's value
    // is always the full, current input value (not an incremental
    // character), so the last call made always reflects what's on screen.
    const user = userEvent.setup()
    // "grocery" matches "Groceries" regardless of query, so every call
    // (including the unfiltered initial load) can safely return it.
    const fetchMock = vi
      .fn()
      .mockImplementation(() => Promise.resolve(jsonResponse({ notes: [note({ title: 'Groceries' })] })))
    vi.stubGlobal('fetch', fetchMock)

    render(<NotesWidget />)
    await waitFor(() => expect(screen.getByText('Groceries')).toBeInTheDocument())

    await user.type(screen.getByLabelText('Search notes'), 'grocery')

    await waitFor(() => {
      const searchCall = fetchMock.mock.calls.find((call: unknown[]) =>
        (call[0] as string).includes('q=grocery'),
      )
      expect(searchCall).toBeDefined()
    })
  })

  it('shows a distinct message when a search has no matches', async () => {
    const user = userEvent.setup()
    const fetchMock = vi.fn().mockImplementation((url: string) =>
      Promise.resolve(
        jsonResponse({ notes: url.includes('q=') ? [] : [note({ title: 'Groceries' })] }),
      ),
    )
    vi.stubGlobal('fetch', fetchMock)

    render(<NotesWidget />)
    await waitFor(() => expect(screen.getByText('Groceries')).toBeInTheDocument())

    await user.type(screen.getByLabelText('Search notes'), 'nomatch')

    await waitFor(() => {
      expect(screen.getByText('No notes match your search.')).toBeInTheDocument()
    })
  })

  it('deletes a note', async () => {
    const user = userEvent.setup()
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(jsonResponse({ notes: [note({ title: 'Groceries' })] }))
      .mockResolvedValueOnce({ ok: true, status: 204, json: async () => undefined })
      .mockResolvedValueOnce(jsonResponse({ notes: [] }))
    vi.stubGlobal('fetch', fetchMock)

    render(<NotesWidget />)
    await waitFor(() => expect(screen.getByText('Groceries')).toBeInTheDocument())

    await user.click(screen.getByLabelText("Delete 'Groceries'"))

    await waitFor(() => {
      expect(screen.getByText('No notes yet.')).toBeInTheDocument()
    })
  })

  it('edits a note title and body inline', async () => {
    const user = userEvent.setup()
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(jsonResponse({ notes: [note({ title: 'Groceries', body: 'Milk' })] }))
      .mockResolvedValueOnce(jsonResponse(note({ title: 'Groceries', body: 'Milk, eggs' })))
      .mockResolvedValueOnce(
        jsonResponse({ notes: [note({ title: 'Groceries', body: 'Milk, eggs' })] }),
      )
    vi.stubGlobal('fetch', fetchMock)

    render(<NotesWidget />)
    await waitFor(() => expect(screen.getByText('Groceries')).toBeInTheDocument())

    await user.click(screen.getByLabelText("Edit 'Groceries'"))
    const bodyInput = screen.getByLabelText('Edit note body')
    await user.clear(bodyInput)
    await user.type(bodyInput, 'Milk, eggs')
    await user.click(screen.getByRole('button', { name: 'Save' }))

    const patchCall = await vi.waitFor(() => {
      const call = fetchMock.mock.calls.find(
        (candidate: unknown[]) => (candidate[1] as RequestInit | undefined)?.method === 'PATCH',
      )
      if (!call) throw new Error('no PATCH call yet')
      return call
    })
    const body = JSON.parse((patchCall[1] as RequestInit).body as string)
    expect(body).toEqual({ title: 'Groceries', body: 'Milk, eggs' })
  })

  it('shows an error message when notes fail to load', async () => {
    vi.stubGlobal('fetch', vi.fn().mockRejectedValue(new Error('network error')))

    render(<NotesWidget />)

    await waitFor(() => {
      expect(screen.getByText('Could not load notes.')).toBeInTheDocument()
    })
  })
})
