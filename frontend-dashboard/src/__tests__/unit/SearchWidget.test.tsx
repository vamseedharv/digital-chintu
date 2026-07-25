import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { SearchWidget } from '../../components/dashboard/SearchWidget'

function jsonResponse(data: unknown, ok = true) {
  return { ok, status: ok ? 200 : 503, json: async () => data }
}

describe('SearchWidget', () => {
  afterEach(() => {
    vi.unstubAllGlobals()
  })

  it('renders a search box', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(jsonResponse({ available: true })))

    render(<SearchWidget />)

    expect(screen.getByRole('heading', { level: 2, name: 'Search' })).toBeInTheDocument()
    expect(screen.getByPlaceholderText('Search the web…')).toBeInTheDocument()
  })

  it('shows an unavailable hint upfront when search is not configured', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(jsonResponse({ available: false })))

    render(<SearchWidget />)

    await waitFor(() => {
      expect(screen.getByRole('alert')).toHaveTextContent(/isn't configured/)
    })
  })

  it('submits a query and shows the results', async () => {
    const user = userEvent.setup()
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(jsonResponse({ available: true }))
      .mockResolvedValueOnce(
        jsonResponse({
          query: 'python asyncio',
          results: [{ title: 'Asyncio docs', url: 'http://docs.python.org', snippet: 'Docs' }],
        }),
      )
    vi.stubGlobal('fetch', fetchMock)

    render(<SearchWidget />)

    await user.type(screen.getByPlaceholderText('Search the web…'), 'python asyncio')
    await user.click(screen.getByRole('button', { name: 'Search' }))

    await waitFor(() => {
      expect(screen.getByRole('link', { name: 'Asyncio docs' })).toHaveAttribute(
        'href',
        'http://docs.python.org',
      )
    })
    expect(screen.getByText('Docs')).toBeInTheDocument()
  })

  it('shows a "no results" message when the search returns nothing', async () => {
    const user = userEvent.setup()
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(jsonResponse({ available: true }))
      .mockResolvedValueOnce(jsonResponse({ query: 'asdkfjh', results: [] }))
    vi.stubGlobal('fetch', fetchMock)

    render(<SearchWidget />)

    await user.type(screen.getByPlaceholderText('Search the web…'), 'asdkfjh')
    await user.click(screen.getByRole('button', { name: 'Search' }))

    await waitFor(() => {
      expect(screen.getByText('No results for "asdkfjh".')).toBeInTheDocument()
    })
  })

  it('shows the unavailable message when the search itself returns 503', async () => {
    const user = userEvent.setup()
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(jsonResponse({ available: true }))
      .mockResolvedValueOnce(jsonResponse({ detail: 'not configured' }, false))
    vi.stubGlobal('fetch', fetchMock)

    render(<SearchWidget />)

    await user.type(screen.getByPlaceholderText('Search the web…'), 'python asyncio')
    await user.click(screen.getByRole('button', { name: 'Search' }))

    await waitFor(() => {
      expect(screen.getByRole('alert')).toHaveTextContent(/isn't configured/)
    })
  })

  it('does not submit a blank query', async () => {
    const fetchMock = vi.fn().mockResolvedValue(jsonResponse({ available: true }))
    vi.stubGlobal('fetch', fetchMock)

    render(<SearchWidget />)

    await waitFor(() => expect(fetchMock).toHaveBeenCalledTimes(1))
    expect(screen.getByRole('button', { name: 'Search' })).toBeDisabled()
  })
})
