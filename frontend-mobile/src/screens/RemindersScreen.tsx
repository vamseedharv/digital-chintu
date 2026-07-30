import React, { useState } from 'react';
import { Alert, FlatList, RefreshControl } from 'react-native';
import { ListRow } from '../components/ListRow';
import { PrimaryButton } from '../components/PrimaryButton';
import { Screen } from '../components/Screen';
import { EmptyView, ErrorView, LoadingView } from '../components/StateViews';
import { TextField } from '../components/TextField';
import { useReminders } from '../hooks/useReminders';

export function RemindersScreen() {
  const { state, refetch, create, setCompleted, remove } = useReminders();
  const [title, setTitle] = useState('');
  const [remindAt, setRemindAt] = useState('');
  const [submitting, setSubmitting] = useState(false);

  const handleCreate = async () => {
    if (!title.trim() || !remindAt.trim()) {
      return;
    }
    setSubmitting(true);
    try {
      await create({ title: title.trim(), remind_at: remindAt.trim() });
      setTitle('');
      setRemindAt('');
    } catch (err) {
      Alert.alert('Could not create reminder', err instanceof Error ? err.message : undefined);
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <Screen>
      <TextField label="Title" value={title} onChangeText={setTitle} placeholder="Water the plants" />
      <TextField
        label="Remind at (ISO 8601 with offset, e.g. 2026-08-01T10:00:00+05:30)"
        value={remindAt}
        onChangeText={setRemindAt}
        placeholder="2026-08-01T10:00:00+05:30"
        autoCapitalize="none"
      />
      <PrimaryButton label="Add reminder" onPress={handleCreate} disabled={submitting} testID="add-reminder" />

      {state.status === 'loading' ? <LoadingView /> : null}
      {state.status === 'unreachable' || state.status === 'error' ? (
        <ErrorView message={state.message} onRetry={refetch} />
      ) : null}
      {state.status === 'ready' && state.data.length === 0 ? (
        <EmptyView message="No reminders yet." />
      ) : null}
      {state.status === 'ready' ? (
        <FlatList
          data={state.data}
          keyExtractor={item => String(item.id)}
          refreshControl={<RefreshControl refreshing={false} onRefresh={refetch} />}
          renderItem={({ item }) => (
            <ListRow
              testID={`reminder-${item.id}`}
              title={item.title}
              subtitle={new Date(item.remind_at).toLocaleString()}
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
