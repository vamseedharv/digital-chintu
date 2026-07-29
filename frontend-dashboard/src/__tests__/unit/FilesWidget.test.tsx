import { render, screen, waitFor } from '@testing-library/react'
import { MemoryRouter } from 'react-router'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { FilesWidget } from '../../components/dashboard/FilesWidget'

function stubFetch(options: {
  available: boolean
  entries?: {
    path: string
    name: string
    is_directory: boolean
    size_bytes: number | null
    modified_at: string
  }[]
}) {
  vi.stubGlobal(
    'fetch',
    vi.fn().mockImplementation((url: string) => {
      if (url.includes('/api/v1/files/status')) {
        return Promise.resolve({
          ok: true,
          json: async () => ({ available: options.available, max_upload_bytes: 1024 }),
        })
      }
      if (url.includes('/api/v1/files')) {
        return Promise.resolve({
          ok: options.available,
          status: options.available ? 200 : 503,
          json: async () => ({ path: '', entries: options.entries ?? [] }),
        })
      }
      return Promise.resolve({ ok: true, json: async () => ({}) })
    }),
  )
}

describe('FilesWidget', () => {
  afterEach(() => {
    vi.unstubAllGlobals()
  })

  it('has an expand link to the full file browser', () => {
    stubFetch({ available: false })

    render(
      <MemoryRouter>
        <FilesWidget />
      </MemoryRouter>,
    )

    expect(screen.getByRole('link', { name: 'Open' })).toHaveAttribute('href', '/files')
  })

  it('shows an unavailable hint when no sandbox root is configured', async () => {
    stubFetch({ available: false })

    render(
      <MemoryRouter>
        <FilesWidget />
      </MemoryRouter>,
    )

    await waitFor(() => {
      expect(screen.getByRole('alert')).toHaveTextContent(/isn’t configured/)
    })
  })

  it('shows an empty-folder message when the sandbox has nothing in it', async () => {
    stubFetch({ available: true, entries: [] })

    render(
      <MemoryRouter>
        <FilesWidget />
      </MemoryRouter>,
    )

    await waitFor(() => {
      expect(screen.getByText('This folder is empty.')).toBeInTheDocument()
    })
  })

  it('lists file and directory names once loaded', async () => {
    stubFetch({
      available: true,
      entries: [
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
    })

    render(
      <MemoryRouter>
        <FilesWidget />
      </MemoryRouter>,
    )

    await waitFor(() => {
      expect(screen.getByText('photos')).toBeInTheDocument()
    })
    expect(screen.getByText('a.txt')).toBeInTheDocument()
  })
})
