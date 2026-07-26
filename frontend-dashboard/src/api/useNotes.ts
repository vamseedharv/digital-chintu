import { useCallback, useEffect, useState } from 'react'
import { createNote, deleteNote, fetchNotes, updateNote } from './notes'
import type { NoteCreate, NoteResponse, NoteUpdate } from './notes'

export type NotesState =
  { kind: 'loading' } | { kind: 'success'; data: NoteResponse[] } | { kind: 'error' }

export interface UseNotesResult {
  state: NotesState
  query: string
  search: (query: string) => void
  create: (body: NoteCreate) => Promise<void>
  update: (id: number, body: NoteUpdate) => Promise<void>
  remove: (id: number) => Promise<void>
}

// No polling — same reasoning as useTodos.ts/useShoppingList.ts: nothing
// but this same client's own mutations ever changes a note's state.
export function useNotes(): UseNotesResult {
  const [state, setState] = useState<NotesState>({ kind: 'loading' })
  const [query, setQuery] = useState('')

  const load = useCallback(async (currentQuery: string) => {
    try {
      const data = await fetchNotes(currentQuery || undefined)
      setState({ kind: 'success', data: data.notes })
    } catch {
      setState({ kind: 'error' })
    }
  }, [])

  useEffect(() => {
    void load(query)
  }, [load, query])

  const search = useCallback((nextQuery: string) => {
    setQuery(nextQuery)
  }, [])

  const create = useCallback(
    async (body: NoteCreate) => {
      await createNote(body)
      await load(query)
    },
    [load, query],
  )

  const update = useCallback(
    async (id: number, body: NoteUpdate) => {
      await updateNote(id, body)
      await load(query)
    },
    [load, query],
  )

  const remove = useCallback(
    async (id: number) => {
      await deleteNote(id)
      await load(query)
    },
    [load, query],
  )

  return { state, query, search, create, update, remove }
}
