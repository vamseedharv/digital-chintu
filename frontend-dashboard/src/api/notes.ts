import { apiDelete, apiGet, apiPatch, apiPost } from './client'

export interface NoteResponse {
  id: number
  title: string | null
  body: string
  created_at: string
  updated_at: string
}

export interface NoteListResponse {
  notes: NoteResponse[]
}

export interface NoteCreate {
  title?: string | null
  body: string
}

export interface NoteUpdate {
  title?: string | null
  body?: string
}

// `query` is this feature's in-app search — a plain filter against the
// notes already stored, not a call to 034_Search's web-search pipeline
// (SearchService/SearchWidget stay web-only; see
// docs/features/021_Notes.md's "Precondition check" for why the two
// stay separate).
export function fetchNotes(query?: string): Promise<NoteListResponse> {
  const suffix = query ? `?q=${encodeURIComponent(query)}` : ''
  return apiGet<NoteListResponse>(`/api/v1/notes${suffix}`)
}

export function createNote(body: NoteCreate): Promise<NoteResponse> {
  return apiPost<NoteResponse>('/api/v1/notes', body)
}

export function updateNote(id: number, body: NoteUpdate): Promise<NoteResponse> {
  return apiPatch<NoteResponse>(`/api/v1/notes/${id}`, body)
}

export function deleteNote(id: number): Promise<void> {
  return apiDelete(`/api/v1/notes/${id}`)
}
