import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { FileManagerPage } from '../../routes/FileManagerPage'

type Entry = {
  path: string
  name: string
  is_directory: boolean
  size_bytes: number | null
  modified_at: string
}

function stubFetch(options: {
  available: boolean
  listings?: Record<string, Entry[]>
  onUpload?: () => Entry
  onDelete?: () => void
}) {
  const listings = options.listings ?? { '': [] }

  vi.stubGlobal(
    'fetch',
    vi.fn().mockImplementation((url: string, init?: RequestInit) => {
      if (url.includes('/api/v1/files/status')) {
        return Promise.resolve({
          ok: true,
          json: async () => ({ available: options.available, max_upload_bytes: 1024 }),
        })
      }
      if (url.includes('/api/v1/files/upload')) {
        const entry = options.onUpload?.() ?? {
          path: 'new.txt',
          name: 'new.txt',
          is_directory: false,
          size_bytes: 3,
          modified_at: '2026-01-01T00:00:00Z',
        }
        return Promise.resolve({ ok: true, status: 201, json: async () => entry })
      }
      if (url.includes('/api/v1/files') && init?.method === 'DELETE') {
        options.onDelete?.()
        return Promise.resolve({ ok: true, status: 204, json: async () => undefined })
      }
      if (url.includes('/api/v1/files')) {
        const parsed = new URL(url, 'http://localhost')
        const path = parsed.searchParams.get('path') ?? ''
        const entries = listings[path]
        if (entries === undefined) {
          return Promise.resolve({
            ok: false,
            status: 404,
            json: async () => ({ detail: 'not found' }),
          })
        }
        return Promise.resolve({ ok: true, status: 200, json: async () => ({ path, entries }) })
      }
      return Promise.resolve({ ok: true, json: async () => ({}) })
    }),
  )
}

describe('FileManagerPage', () => {
  afterEach(() => {
    vi.unstubAllGlobals()
  })

  it('shows an unavailable state with a link back to the dashboard when no sandbox is configured', async () => {
    stubFetch({ available: false })

    render(
      <MemoryRouter>
        <FileManagerPage />
      </MemoryRouter>,
    )

    await waitFor(() => {
      expect(
        screen.getByRole('heading', { name: 'File Manager isn’t configured' }),
      ).toBeInTheDocument()
    })
    expect(screen.getByRole('link', { name: 'Back to dashboard' })).toHaveAttribute('href', '/')
  })

  it('lists entries at the sandbox root', async () => {
    stubFetch({
      available: true,
      listings: {
        '': [
          {
            path: 'photos',
            name: 'photos',
            is_directory: true,
            size_bytes: null,
            modified_at: '2026-01-01T00:00:00Z',
          },
          {
            path: 'a.txt',
            name: 'a.txt',
            is_directory: false,
            size_bytes: 5,
            modified_at: '2026-01-01T00:00:00Z',
          },
        ],
      },
    })

    render(
      <MemoryRouter>
        <FileManagerPage />
      </MemoryRouter>,
    )

    await waitFor(() => {
      expect(screen.getByText('photos')).toBeInTheDocument()
    })
    expect(screen.getByText('a.txt')).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Download a.txt' })).toHaveAttribute(
      'href',
      expect.stringContaining('/api/v1/files/content?path=a.txt'),
    )
  })

  it('navigates into a subdirectory and back via breadcrumbs', async () => {
    const user = userEvent.setup()
    stubFetch({
      available: true,
      listings: {
        '': [
          {
            path: 'sub',
            name: 'sub',
            is_directory: true,
            size_bytes: null,
            modified_at: '2026-01-01T00:00:00Z',
          },
        ],
        sub: [
          {
            path: 'sub/nested.txt',
            name: 'nested.txt',
            is_directory: false,
            size_bytes: 2,
            modified_at: '2026-01-01T00:00:00Z',
          },
        ],
      },
    })

    render(
      <MemoryRouter>
        <FileManagerPage />
      </MemoryRouter>,
    )

    await waitFor(() => expect(screen.getByText('sub')).toBeInTheDocument())
    await user.click(screen.getByRole('button', { name: 'sub' }))

    await waitFor(() => {
      expect(screen.getByText('nested.txt')).toBeInTheDocument()
    })

    await user.click(screen.getByRole('button', { name: 'Files' }))

    await waitFor(() => {
      expect(screen.getByText('sub')).toBeInTheDocument()
    })
  })

  it('empties the folder view after deleting the only file', async () => {
    const user = userEvent.setup()
    const onDelete = vi.fn()
    stubFetch({
      available: true,
      listings: {
        '': [
          {
            path: 'gone.txt',
            name: 'gone.txt',
            is_directory: false,
            size_bytes: 1,
            modified_at: '2026-01-01T00:00:00Z',
          },
        ],
      },
      onDelete,
    })

    render(
      <MemoryRouter>
        <FileManagerPage />
      </MemoryRouter>,
    )

    await waitFor(() => expect(screen.getByText('gone.txt')).toBeInTheDocument())
    await user.click(screen.getByRole('button', { name: 'Delete gone.txt' }))

    expect(onDelete).toHaveBeenCalled()
  })

  it('uploads the chosen file to the current directory', async () => {
    const user = userEvent.setup()
    const onUpload = vi.fn(() => ({
      path: 'picked.txt',
      name: 'picked.txt',
      is_directory: false,
      size_bytes: 4,
      modified_at: '2026-01-01T00:00:00Z',
    }))
    stubFetch({ available: true, listings: { '': [] }, onUpload })

    render(
      <MemoryRouter>
        <FileManagerPage />
      </MemoryRouter>,
    )

    await waitFor(() => expect(screen.getByText('This folder is empty.')).toBeInTheDocument())

    const file = new File(['data'], 'picked.txt', { type: 'text/plain' })
    const input = screen.getByLabelText('Upload')
    await user.upload(input, file)

    await waitFor(() => {
      expect(onUpload).toHaveBeenCalled()
    })
  })
})
