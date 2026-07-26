import { apiDelete, apiGet, apiPatch, apiPost } from './client'

export interface ShoppingItemResponse {
  id: number
  name: string
  quantity: string | null
  completed: boolean
  created_at: string
  updated_at: string
}

export interface ShoppingItemListResponse {
  items: ShoppingItemResponse[]
}

export interface ShoppingItemCreate {
  name: string
  quantity?: string | null
}

export interface ShoppingItemUpdate {
  name?: string
  quantity?: string | null
  completed?: boolean
}

export function fetchShoppingItems(): Promise<ShoppingItemListResponse> {
  return apiGet<ShoppingItemListResponse>('/api/v1/shopping-list')
}

export function createShoppingItem(body: ShoppingItemCreate): Promise<ShoppingItemResponse> {
  return apiPost<ShoppingItemResponse>('/api/v1/shopping-list', body)
}

export function updateShoppingItem(
  id: number,
  body: ShoppingItemUpdate,
): Promise<ShoppingItemResponse> {
  return apiPatch<ShoppingItemResponse>(`/api/v1/shopping-list/${id}`, body)
}

export function deleteShoppingItem(id: number): Promise<void> {
  return apiDelete(`/api/v1/shopping-list/${id}`)
}
