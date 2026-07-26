import { useCallback, useEffect, useState } from 'react'
import { createTodo, deleteTodo, fetchTodos, updateTodo } from './todos'
import type { TodoCreate, TodoResponse, TodoUpdate } from './todos'

export type TodosState =
  { kind: 'loading' } | { kind: 'success'; data: TodoResponse[] } | { kind: 'error' }

export interface UseTodosResult {
  state: TodosState
  create: (body: TodoCreate) => Promise<void>
  update: (id: number, body: TodoUpdate) => Promise<void>
  remove: (id: number) => Promise<void>
}

// Unlike useReminders.ts, this doesn't poll: a todo's state only ever
// changes through a create/update/delete call this same client makes
// itself (see docs/features/019_Todo.md's "Precondition check" — there's
// no scheduler job that could change a todo's state in the background the
// way 017_Reminders' due-check sweep does), so refetching after each
// mutation is already the whole picture.
export function useTodos(): UseTodosResult {
  const [state, setState] = useState<TodosState>({ kind: 'loading' })

  const load = useCallback(async () => {
    try {
      const data = await fetchTodos()
      setState({ kind: 'success', data: data.todos })
    } catch {
      setState({ kind: 'error' })
    }
  }, [])

  useEffect(() => {
    void load()
  }, [load])

  const create = useCallback(
    async (body: TodoCreate) => {
      await createTodo(body)
      await load()
    },
    [load],
  )

  const update = useCallback(
    async (id: number, body: TodoUpdate) => {
      await updateTodo(id, body)
      await load()
    },
    [load],
  )

  const remove = useCallback(
    async (id: number) => {
      await deleteTodo(id)
      await load()
    },
    [load],
  )

  return { state, create, update, remove }
}
