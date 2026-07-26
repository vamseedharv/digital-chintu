import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { ShoppingListWidget } from '../../components/dashboard/ShoppingListWidget'
import type { ShoppingItemResponse } from '../../api/shopping'

function jsonResponse(data: unknown, ok = true) {
  return { ok, status: ok ? 200 : 422, json: async () => data }
}

function item(overrides: Partial<ShoppingItemResponse> = {}): ShoppingItemResponse {
  return {
    id: 1,
    name: 'Milk',
    quantity: null,
    completed: false,
    created_at: '2026-01-01T00:00:00Z',
    updated_at: '2026-01-01T00:00:00Z',
    ...overrides,
  }
}

describe('ShoppingListWidget', () => {
  afterEach(() => {
    vi.unstubAllGlobals()
  })

  beforeEach(() => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(jsonResponse({ items: [] })))
  })

  it('renders the title and an add form', () => {
    render(<ShoppingListWidget />)

    expect(screen.getByRole('heading', { level: 2, name: 'Shopping list' })).toBeInTheDocument()
    expect(screen.getByLabelText('Item name')).toBeInTheDocument()
    expect(screen.getByLabelText('Quantity')).toBeInTheDocument()
  })

  it('shows an empty state when there are no items', async () => {
    render(<ShoppingListWidget />)

    await waitFor(() => {
      expect(screen.getByText('The shopping list is empty.')).toBeInTheDocument()
    })
  })

  it('lists fetched items, including quantity', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue(jsonResponse({ items: [item({ name: 'Milk', quantity: '2 gallons' })] })),
    )

    render(<ShoppingListWidget />)

    await waitFor(() => {
      expect(screen.getByText('Milk')).toBeInTheDocument()
    })
    expect(screen.getByText('(2 gallons)')).toBeInTheDocument()
  })

  it('submits a new item without a quantity', async () => {
    const user = userEvent.setup()
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(jsonResponse({ items: [] }))
      .mockResolvedValueOnce(jsonResponse(item({ name: 'Milk' }), true))
      .mockResolvedValueOnce(jsonResponse({ items: [item({ name: 'Milk' })] }))
    vi.stubGlobal('fetch', fetchMock)

    render(<ShoppingListWidget />)
    await waitFor(() => expect(screen.getByText('The shopping list is empty.')).toBeInTheDocument())

    await user.type(screen.getByLabelText('Item name'), 'Milk')
    await user.click(screen.getByRole('button', { name: 'Add' }))

    await waitFor(() => {
      expect(screen.getByText('Milk')).toBeInTheDocument()
    })
    const postCall = fetchMock.mock.calls.find(
      (call: unknown[]) => (call[1] as RequestInit | undefined)?.method === 'POST',
    )
    expect(postCall).toBeDefined()
    const body = JSON.parse((postCall![1] as RequestInit).body as string)
    expect(body).toEqual({ name: 'Milk', quantity: null })
  })

  it('does not submit a blank name', async () => {
    const fetchMock = vi.fn().mockResolvedValue(jsonResponse({ items: [] }))
    vi.stubGlobal('fetch', fetchMock)

    render(<ShoppingListWidget />)

    await waitFor(() => expect(fetchMock).toHaveBeenCalledTimes(1))
    expect(screen.getByRole('button', { name: 'Add' })).toBeDisabled()
  })

  it('marks an item bought via the checkbox', async () => {
    const user = userEvent.setup()
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(jsonResponse({ items: [item({ name: 'Milk' })] }))
      .mockResolvedValueOnce(jsonResponse(item({ name: 'Milk', completed: true })))
      .mockResolvedValueOnce(jsonResponse({ items: [item({ name: 'Milk', completed: true })] }))
    vi.stubGlobal('fetch', fetchMock)

    render(<ShoppingListWidget />)
    await waitFor(() => expect(screen.getByText('Milk')).toBeInTheDocument())

    await user.click(screen.getByLabelText("Mark 'Milk' as bought"))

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

  it('deletes an item', async () => {
    const user = userEvent.setup()
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(jsonResponse({ items: [item({ name: 'Milk' })] }))
      .mockResolvedValueOnce({ ok: true, status: 204, json: async () => undefined })
      .mockResolvedValueOnce(jsonResponse({ items: [] }))
    vi.stubGlobal('fetch', fetchMock)

    render(<ShoppingListWidget />)
    await waitFor(() => expect(screen.getByText('Milk')).toBeInTheDocument())

    await user.click(screen.getByLabelText("Delete 'Milk'"))

    await waitFor(() => {
      expect(screen.getByText('The shopping list is empty.')).toBeInTheDocument()
    })
  })

  it('edits an item name and quantity inline', async () => {
    const user = userEvent.setup()
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(jsonResponse({ items: [item({ name: 'Milk' })] }))
      .mockResolvedValueOnce(jsonResponse(item({ name: 'Oat milk', quantity: '1 gallon' })))
      .mockResolvedValueOnce(
        jsonResponse({ items: [item({ name: 'Oat milk', quantity: '1 gallon' })] }),
      )
    vi.stubGlobal('fetch', fetchMock)

    render(<ShoppingListWidget />)
    await waitFor(() => expect(screen.getByText('Milk')).toBeInTheDocument())

    await user.click(screen.getByLabelText("Edit 'Milk'"))
    const nameInput = screen.getByLabelText('Edit item name')
    await user.clear(nameInput)
    await user.type(nameInput, 'Oat milk')
    const quantityInput = screen.getByLabelText('Edit quantity')
    await user.type(quantityInput, '1 gallon')
    await user.click(screen.getByRole('button', { name: 'Save' }))

    await waitFor(() => {
      expect(screen.getByText('Oat milk')).toBeInTheDocument()
    })

    const patchCall = fetchMock.mock.calls.find(
      (call: unknown[]) => (call[1] as RequestInit | undefined)?.method === 'PATCH',
    )
    const body = JSON.parse((patchCall![1] as RequestInit).body as string)
    expect(body).toEqual({ name: 'Oat milk', quantity: '1 gallon' })
  })

  it('shows an error message when the list fails to load', async () => {
    vi.stubGlobal('fetch', vi.fn().mockRejectedValue(new Error('network error')))

    render(<ShoppingListWidget />)

    await waitFor(() => {
      expect(screen.getByText('Could not load the shopping list.')).toBeInTheDocument()
    })
  })
})
