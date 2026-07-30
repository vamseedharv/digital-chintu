import { apiClient } from './client';

export interface ShoppingItem {
  id: number;
  name: string;
  quantity: string | null;
  completed: boolean;
  created_at: string;
  updated_at: string;
}

interface ShoppingItemListResponse {
  items: ShoppingItem[];
}

export interface ShoppingItemCreateInput {
  name: string;
  quantity?: string | null;
}

export interface ShoppingItemUpdateInput {
  name?: string;
  /** Explicit `null` clears the quantity; omit the field to leave it unchanged. */
  quantity?: string | null;
  completed?: boolean;
}

export const shoppingListApi = {
  list: (): Promise<ShoppingItem[]> =>
    apiClient.get<ShoppingItemListResponse>('/shopping-list').then(r => r.items),
  create: (input: ShoppingItemCreateInput): Promise<ShoppingItem> =>
    apiClient.post<ShoppingItem>('/shopping-list', input),
  update: (id: number, patch: ShoppingItemUpdateInput): Promise<ShoppingItem> =>
    apiClient.patch<ShoppingItem>(`/shopping-list/${id}`, patch),
  remove: (id: number): Promise<void> => apiClient.delete(`/shopping-list/${id}`),
};
