import React, { useState } from 'react';
import { Alert, FlatList, RefreshControl } from 'react-native';
import { ListRow } from '../components/ListRow';
import { PrimaryButton } from '../components/PrimaryButton';
import { Screen } from '../components/Screen';
import { EmptyView, ErrorView, LoadingView } from '../components/StateViews';
import { TextField } from '../components/TextField';
import { useNotes } from '../hooks/useNotes';

export function NotesScreen() {
  const { state, refetch, create, remove, query, setQuery } = useNotes();
  const [title, setTitle] = useState('');
  const [body, setBody] = useState('');
  const [submitting, setSubmitting] = useState(false);

  const handleCreate = async () => {
    if (!body.trim()) {
      return;
    }
    setSubmitting(true);
    try {
      await create({ title: title.trim() || undefined, body: body.trim() });
      setTitle('');
      setBody('');
    } catch (err) {
      Alert.alert('Could not create note', err instanceof Error ? err.message : undefined);
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <Screen>
      <TextField
        label="Search"
        value={query}
        onChangeText={setQuery}
        placeholder="Search notes..."
        testID="notes-search"
      />
      <TextField label="Title (optional)" value={title} onChangeText={setTitle} placeholder="Groceries" />
      <TextField
        label="Body"
        value={body}
        onChangeText={setBody}
        placeholder="Write a note..."
        multiline
      />
      <PrimaryButton label="Add note" onPress={handleCreate} disabled={submitting} testID="add-note" />

      {state.status === 'loading' ? <LoadingView /> : null}
      {state.status === 'unreachable' || state.status === 'error' ? (
        <ErrorView message={state.message} onRetry={refetch} />
      ) : null}
      {state.status === 'ready' && state.data.length === 0 ? (
        <EmptyView message={query ? 'No notes match your search.' : 'No notes yet.'} />
      ) : null}
      {state.status === 'ready' ? (
        <FlatList
          data={state.data}
          keyExtractor={item => String(item.id)}
          refreshControl={<RefreshControl refreshing={false} onRefresh={refetch} />}
          renderItem={({ item }) => (
            <ListRow
              testID={`note-${item.id}`}
              title={item.title || item.body.slice(0, 40)}
              subtitle={item.title ? item.body.slice(0, 80) : undefined}
              onDelete={() => remove(item.id)}
            />
          )}
        />
      ) : null}
    </Screen>
  );
}
