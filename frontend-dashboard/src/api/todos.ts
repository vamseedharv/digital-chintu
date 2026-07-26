import { apiDelete, apiGet, apiPatch, apiPost } from './client'

export interface TodoResponse {
  id: number
  title: string
  description: string | null
  due_at: string | null
  completed: boolean
  created_at: string
  updated_at: string
}

export interface TodoListResponse {
  todos: TodoResponse[]
}

export interface TodoCreate {
  title: string
  description?: string | null
  due_at?: string | null
}

export interface TodoUpdate {
  title?: string
  description?: string | null
  due_at?: string | null
  completed?: boolean
}

export function fetchTodos(): Promise<TodoListResponse> {
  return apiGet<TodoListResponse>('/api/v1/todos')
}

export function createTodo(body: TodoCreate): Promise<TodoResponse> {
  return apiPost<TodoResponse>('/api/v1/todos', body)
}

export function updateTodo(id: number, body: TodoUpdate): Promise<TodoResponse> {
  return apiPatch<TodoResponse>(`/api/v1/todos/${id}`, body)
}

export function deleteTodo(id: number): Promise<void> {
  return apiDelete(`/api/v1/todos/${id}`)
}
