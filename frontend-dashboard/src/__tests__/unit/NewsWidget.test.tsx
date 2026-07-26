import { render, screen, waitFor } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { NewsWidget } from '../../components/dashboard/NewsWidget'
import type { NewsHeadlineResponse } from '../../api/news'

function jsonResponse(data: unknown, ok = true, status = ok ? 200 : 503) {
  return { ok, status, json: async () => data }
}

function headline(overrides: Partial<NewsHeadlineResponse> = {}): NewsHeadlineResponse {
  return {
    title: 'Example headline',
    link: 'https://example.com/headline',
    published_at: '2026-02-01T14:00:00Z',
    source: 'Example News',
    summary: null,
    ...overrides,
  }
}

describe('NewsWidget', () => {
  afterEach(() => {
    vi.unstubAllGlobals()
  })

  it('renders the title', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(jsonResponse({ headlines: [] })))

    render(<NewsWidget />)

    expect(screen.getByRole('heading', { level: 2, name: 'News' })).toBeInTheDocument()
  })

  it('shows an unconfigured hint when no feed is configured (503)', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue(jsonResponse({ detail: 'not configured' }, false)),
    )

    render(<NewsWidget />)

    await waitFor(() => {
      expect(screen.getByText(/isn't connected yet/)).toBeInTheDocument()
    })
  })

  it('shows an empty state when there are no headlines', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(jsonResponse({ headlines: [] })))

    render(<NewsWidget />)

    await waitFor(() => {
      expect(screen.getByText('No headlines right now.')).toBeInTheDocument()
    })
  })

  it('lists fetched headlines as links', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue(jsonResponse({ headlines: [headline({ title: 'Big news' })] })),
    )

    render(<NewsWidget />)

    await waitFor(() => {
      expect(screen.getByRole('link', { name: 'Big news' })).toBeInTheDocument()
    })
    expect(screen.getByRole('link', { name: 'Big news' })).toHaveAttribute(
      'href',
      'https://example.com/headline',
    )
  })

  it('opens headline links in a new tab safely', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue(jsonResponse({ headlines: [headline()] })),
    )

    render(<NewsWidget />)

    const link = await screen.findByRole('link', { name: 'Example headline' })
    expect(link).toHaveAttribute('target', '_blank')
    expect(link).toHaveAttribute('rel', expect.stringContaining('noopener'))
  })

  it('shows the source alongside the headline', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue(
        jsonResponse({ headlines: [headline({ title: 'Big news', source: 'Example News' })] }),
      ),
    )

    render(<NewsWidget />)

    await waitFor(() => {
      expect(screen.getByText(/Example News/)).toBeInTheDocument()
    })
  })

  it('shows a generic error message when the fetch fails outright', async () => {
    vi.stubGlobal('fetch', vi.fn().mockRejectedValue(new Error('network error')))

    render(<NewsWidget />)

    await waitFor(() => {
      expect(screen.getByText('Could not load the news.')).toBeInTheDocument()
    })
  })
})
