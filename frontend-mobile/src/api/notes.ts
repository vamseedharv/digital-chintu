import { apiClient } from './client';

export interface Note {
  id: number;
  title: string | null;
  body: string;
  created_at: string;
  updated_at: string;
}

interface NoteListResponse {
  notes: Note[];
}

export interface NoteCreateInput {
  title?: string | null;
  body: string;
}

export interface NoteUpdateInput {
  /** Explicit `null` clears the title; omit the field to leave it unchanged. */
  title?: string | null;
  body?: string;
}

export const notesApi = {
  list: (query?: string): Promise<Note[]> =>
    apiClient
      .get<NoteListResponse>(query ? `/notes?q=${encodeURIComponent(query)}` : '/notes')
      .then(r => r.notes),
  create: (input: NoteCreateInput): Promise<Note> => apiClient.post<Note>('/notes', input),
  update: (id: number, patch: NoteUpdateInput): Promise<Note> =>
    apiClient.patch<Note>(`/notes/${id}`, patch),
  remove: (id: number): Promise<void> => apiClient.delete(`/notes/${id}`),
};
