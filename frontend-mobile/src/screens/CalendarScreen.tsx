import React from 'react';
import { Alert, FlatList, RefreshControl, StyleSheet, Text, View } from 'react-native';
import { PrimaryButton } from '../components/PrimaryButton';
import { Screen } from '../components/Screen';
import { EmptyView, ErrorView, LoadingView } from '../components/StateViews';
import { CalendarEvent, useCalendar } from '../hooks/useCalendar';
import { useAppTheme } from '../theme/useAppTheme';

function EventRow({ event, onRemindMe }: { event: CalendarEvent; onRemindMe: () => void }) {
  const { colors } = useAppTheme();
  return (
    <View style={[styles.row, { backgroundColor: colors.surface, borderColor: colors.border }]}>
      <Text style={[styles.title, { color: colors.text }]}>{event.title}</Text>
      <Text style={[styles.subtitle, { color: colors.textMuted }]}>
        {event.all_day ? 'All day' : new Date(event.start).toLocaleString()}
        {event.location ? ` · ${event.location}` : ''}
      </Text>
      <PrimaryButton label="Remind me" onPress={onRemindMe} />
    </View>
  );
}

export function CalendarScreen() {
  const { state, refetch, remindMe } = useCalendar();

  const handleRemindMe = async (event: CalendarEvent) => {
    try {
      await remindMe(event);
      Alert.alert('Reminder created', `You'll be reminded for "${event.title}".`);
    } catch (err) {
      Alert.alert('Could not create reminder', err instanceof Error ? err.message : undefined);
    }
  };

  return (
    <Screen>
      {state.status === 'loading' ? <LoadingView /> : null}
      {state.status === 'unreachable' || state.status === 'error' ? (
        <ErrorView message={state.message} onRetry={refetch} />
      ) : null}
      {state.status === 'ready' && !state.data.available ? (
        <EmptyView message="Google Calendar is not configured. Set a calendar feed URL in Settings." />
      ) : null}
      {state.status === 'ready' && state.data.available && state.data.events.length === 0 ? (
        <EmptyView message="No upcoming events." />
      ) : null}
      {state.status === 'ready' && state.data.available ? (
        <FlatList
          data={state.data.events}
          keyExtractor={item => item.uid}
          refreshControl={<RefreshControl refreshing={false} onRefresh={refetch} />}
          renderItem={({ item }) => (
            <EventRow event={item} onRemindMe={() => handleRemindMe(item)} />
          )}
        />
      ) : null}
    </Screen>
  );
}

const styles = StyleSheet.create({
  row: {
    borderWidth: StyleSheet.hairlineWidth,
    borderRadius: 12,
    padding: 14,
    marginBottom: 10,
  },
  title: {
    fontSize: 16,
    fontWeight: '600',
  },
  subtitle: {
    fontSize: 13,
    marginTop: 2,
    marginBottom: 10,
  },
});
