import React, { useState } from 'react';
import { Alert, FlatList, RefreshControl } from 'react-native';
import { ListRow } from '../components/ListRow';
import { PrimaryButton } from '../components/PrimaryButton';
import { Screen } from '../components/Screen';
import { EmptyView, ErrorView, LoadingView } from '../components/StateViews';
import { TextField } from '../components/TextField';
import { useShoppingList } from '../hooks/useShoppingList';

export function ShoppingListScreen() {
  const { state, refetch, create, setCompleted, remove } = useShoppingList();
  const [name, setName] = useState('');
  const [quantity, setQuantity] = useState('');
  const [submitting, setSubmitting] = useState(false);

  const handleCreate = async () => {
    if (!name.trim()) {
      return;
    }
    setSubmitting(true);
    try {
      await create({ name: name.trim(), quantity: quantity.trim() || undefined });
      setName('');
      setQuantity('');
    } catch (err) {
      Alert.alert('Could not add item', err instanceof Error ? err.message : undefined);
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <Screen>
      <TextField label="Item" value={name} onChangeText={setName} placeholder="Milk" />
      <TextField label="Quantity (optional)" value={quantity} onChangeText={setQuantity} placeholder="2 liters" />
      <PrimaryButton label="Add item" onPress={handleCreate} disabled={submitting} testID="add-shopping-item" />

      {state.status === 'loading' ? <LoadingView /> : null}
      {state.status === 'unreachable' || state.status === 'error' ? (
        <ErrorView message={state.message} onRetry={refetch} />
      ) : null}
      {state.status === 'ready' && state.data.length === 0 ? (
        <EmptyView message="Shopping list is empty." />
      ) : null}
      {state.status === 'ready' ? (
        <FlatList
          data={[...state.data].sort((a, b) => Number(a.completed) - Number(b.completed))}
          keyExtractor={item => String(item.id)}
          refreshControl={<RefreshControl refreshing={false} onRefresh={refetch} />}
          renderItem={({ item }) => (
            <ListRow
              testID={`shopping-item-${item.id}`}
              title={item.name}
              subtitle={item.quantity ?? undefined}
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
