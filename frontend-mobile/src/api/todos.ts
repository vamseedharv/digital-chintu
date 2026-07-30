import { apiClient } from './client';

export interface Todo {
  id: number;
  title: string;
  description: string | null;
  due_at: string | null;
  completed: boolean;
  created_at: string;
  updated_at: string;
}

interface TodoListResponse {
  todos: Todo[];
}

export interface TodoCreateInput {
  title: string;
  description?: string | null;
  due_at?: string | null;
}

export interface TodoUpdateInput {
  title?: string;
  description?: string | null;
  /** Explicit `null` clears the due date; omit the field to leave it unchanged. */
  due_at?: string | null;
  completed?: boolean;
}

export const todosApi = {
  list: (): Promise<Todo[]> => apiClient.get<TodoListResponse>('/todos').then(r => r.todos),
  create: (input: TodoCreateInput): Promise<Todo> => apiClient.post<Todo>('/todos', input),
  update: (id: number, patch: TodoUpdateInput): Promise<Todo> =>
    apiClient.patch<Todo>(`/todos/${id}`, patch),
  remove: (id: number): Promise<void> => apiClient.delete(`/todos/${id}`),
};
