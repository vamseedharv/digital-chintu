import { useCallback, useState } from 'react';
import { Note, NoteCreateInput, notesApi } from '../api/notes';
import { useApiResource } from './useApiResource';

export function useNotes() {
  const [query, setQuery] = useState('');
  const fetcher = useCallback(() => notesApi.list(query || undefined), [query]);
  const { state, refetch } = useApiResource(fetcher);

  const create = useCallback(
    async (input: NoteCreateInput) => {
      await notesApi.create(input);
      await refetch();
    },
    [refetch],
  );

  const remove = useCallback(
    async (id: number) => {
      await notesApi.remove(id);
      await refetch();
    },
    [refetch],
  );

  return { state, refetch, create, remove, query, setQuery };
}

export type { Note };
