import { useCallback, useEffect, useState } from 'react'
import {
  createShoppingItem,
  deleteShoppingItem,
  fetchShoppingItems,
  updateShoppingItem,
} from './shopping'
import type { ShoppingItemCreate, ShoppingItemResponse, ShoppingItemUpdate } from './shopping'

export type ShoppingListState =
  | { kind: 'loading' }
  | { kind: 'success'; data: ShoppingItemResponse[] }
  | { kind: 'error' }

export interface UseShoppingListResult {
  state: ShoppingListState
  create: (body: ShoppingItemCreate) => Promise<void>
  update: (id: number, body: ShoppingItemUpdate) => Promise<void>
  remove: (id: number) => Promise<void>
}

// No polling — same reasoning as useTodos.ts: nothing but this same
// client's own mutations ever changes a shopping item's state (no
// scheduler, no background process), so refetching after each call is
// already the complete picture. The one other writer is the voice intent
// path (add_to_shopping_list), which happens server-side outside this
// tab's own knowledge either way — same limitation useTodos.ts accepts.
export function useShoppingList(): UseShoppingListResult {
  const [state, setState] = useState<ShoppingListState>({ kind: 'loading' })

  const load = useCallback(async () => {
    try {
      const data = await fetchShoppingItems()
      setState({ kind: 'success', data: data.items })
    } catch {
      setState({ kind: 'error' })
    }
  }, [])

  useEffect(() => {
    void load()
  }, [load])

  const create = useCallback(
    async (body: ShoppingItemCreate) => {
      await createShoppingItem(body)
      await load()
    },
    [load],
  )

  const update = useCallback(
    async (id: number, body: ShoppingItemUpdate) => {
      await updateShoppingItem(id, body)
      await load()
    },
    [load],
  )

  const remove = useCallback(
    async (id: number) => {
      await deleteShoppingItem(id)
      await load()
    },
    [load],
  )

  return { state, create, update, remove }
}
