import React, { useState } from 'react';
import { Alert, FlatList, RefreshControl } from 'react-native';
import { ListRow } from '../components/ListRow';
import { PrimaryButton } from '../components/PrimaryButton';
import { Screen } from '../components/Screen';
import { EmptyView, ErrorView, LoadingView } from '../components/StateViews';
import { TextField } from '../components/TextField';
import { useTodos } from '../hooks/useTodos';

function isOverdue(dueAt: string | null, completed: boolean): boolean {
  return !completed && !!dueAt && new Date(dueAt).getTime() < Date.now();
}

export function TodosScreen() {
  const { state, refetch, create, setCompleted, remove } = useTodos();
  const [title, setTitle] = useState('');
  const [dueAt, setDueAt] = useState('');
  const [submitting, setSubmitting] = useState(false);

  const handleCreate = async () => {
    if (!title.trim()) {
      return;
    }
    setSubmitting(true);
    try {
      await create({ title: title.trim(), due_at: dueAt.trim() || undefined });
      setTitle('');
      setDueAt('');
    } catch (err) {
      Alert.alert('Could not create todo', err instanceof Error ? err.message : undefined);
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <Screen>
      <TextField label="Title" value={title} onChangeText={setTitle} placeholder="Submit report" />
      <TextField
        label="Due at (optional, ISO 8601 with offset)"
        value={dueAt}
        onChangeText={setDueAt}
        placeholder="2026-08-01T17:00:00+05:30"
        autoCapitalize="none"
      />
      <PrimaryButton label="Add todo" onPress={handleCreate} disabled={submitting} testID="add-todo" />

      {state.status === 'loading' ? <LoadingView /> : null}
      {state.status === 'unreachable' || state.status === 'error' ? (
        <ErrorView message={state.message} onRetry={refetch} />
      ) : null}
      {state.status === 'ready' && state.data.length === 0 ? (
        <EmptyView message="No todos yet." />
      ) : null}
      {state.status === 'ready' ? (
        <FlatList
          data={state.data}
          keyExtractor={item => String(item.id)}
          refreshControl={<RefreshControl refreshing={false} onRefresh={refetch} />}
          renderItem={({ item }) => (
            <ListRow
              testID={`todo-${item.id}`}
              title={item.title}
              subtitle={item.due_at ? new Date(item.due_at).toLocaleString() : undefined}
              badge={isOverdue(item.due_at, item.completed) ? 'Overdue' : undefined}
              checked={item.completed}
              onToggleChecked={next => setCompleted(item.id, next)}
              onDelete={() => remove(item.id)}
            />
          )}
        />
      ) : null}
    </Screen>
  );
}
