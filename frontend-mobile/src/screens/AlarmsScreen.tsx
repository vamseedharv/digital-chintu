import React, { useState } from 'react';
import { Alert, FlatList, Pressable, RefreshControl, StyleSheet, Text, View } from 'react-native';
import { ListRow } from '../components/ListRow';
import { PrimaryButton } from '../components/PrimaryButton';
import { Screen } from '../components/Screen';
import { EmptyView, ErrorView, LoadingView } from '../components/StateViews';
import { TextField } from '../components/TextField';
import { ALL_WEEKDAYS, Weekday } from '../api/alarms';
import { useAlarms } from '../hooks/useAlarms';
import { useAppTheme } from '../theme/useAppTheme';

const WEEKDAY_SHORT: Record<Weekday, string> = {
  monday: 'Mon',
  tuesday: 'Tue',
  wednesday: 'Wed',
  thursday: 'Thu',
  friday: 'Fri',
  saturday: 'Sat',
  sunday: 'Sun',
};

export function AlarmsScreen() {
  const { state, refetch, create, setEnabled, remove } = useAlarms();
  const { colors } = useAppTheme();
  const [label, setLabel] = useState('');
  const [timeOfDay, setTimeOfDay] = useState('');
  const [days, setDays] = useState<Weekday[]>([]);
  const [submitting, setSubmitting] = useState(false);

  const toggleDay = (day: Weekday) => {
    setDays(prev => (prev.includes(day) ? prev.filter(d => d !== day) : [...prev, day]));
  };

  const handleCreate = async () => {
    if (!label.trim() || !timeOfDay.trim() || days.length === 0) {
      return;
    }
    setSubmitting(true);
    try {
      await create({ label: label.trim(), time_of_day: timeOfDay.trim(), days_of_week: days });
      setLabel('');
      setTimeOfDay('');
      setDays([]);
    } catch (err) {
      Alert.alert('Could not create alarm', err instanceof Error ? err.message : undefined);
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <Screen>
      <TextField label="Label" value={label} onChangeText={setLabel} placeholder="Wake up" />
      <TextField
        label="Time of day (HH:MM, local time)"
        value={timeOfDay}
        onChangeText={setTimeOfDay}
        placeholder="07:00"
        autoCapitalize="none"
      />
      <View style={styles.weekdayRow}>
        {ALL_WEEKDAYS.map(day => {
          const selected = days.includes(day);
          return (
            <Pressable
              key={day}
              onPress={() => toggleDay(day)}
              accessibilityRole="button"
              accessibilityState={{ selected }}
              accessibilityLabel={`Toggle ${day}`}
              style={[
                styles.dayChip,
                {
                  borderColor: colors.border,
                  backgroundColor: selected ? colors.accent : colors.surface,
                },
              ]}
            >
              <Text style={{ color: selected ? '#ffffff' : colors.text }}>
                {WEEKDAY_SHORT[day]}
              </Text>
            </Pressable>
          );
        })}
      </View>
      <PrimaryButton label="Add alarm" onPress={handleCreate} disabled={submitting} testID="add-alarm" />

      {state.status === 'loading' ? <LoadingView /> : null}
      {state.status === 'unreachable' || state.status === 'error' ? (
        <ErrorView message={state.message} onRetry={refetch} />
      ) : null}
      {state.status === 'ready' && state.data.length === 0 ? (
        <EmptyView message="No alarms yet." />
      ) : null}
      {state.status === 'ready' ? (
        <FlatList
          data={state.data}
          keyExtractor={item => String(item.id)}
          refreshControl={<RefreshControl refreshing={false} onRefresh={refetch} />}
          renderItem={({ item }) => (
            <ListRow
              testID={`alarm-${item.id}`}
              title={item.label}
              subtitle={`${item.time_of_day.slice(0, 5)} · ${item.days_of_week
                .map(d => WEEKDAY_SHORT[d])
                .join(', ')}`}
              enabled={item.enabled}
              onToggleEnabled={next => setEnabled(item.id, next)}
              onDelete={() => remove(item.id)}
            />
          )}
        />
      ) : null}
    </Screen>
  );
}

const styles = StyleSheet.create({
  weekdayRow: {
    flexDirection: 'row',
    flexWrap: 'wrap',
    gap: 8,
    marginBottom: 16,
  },
  dayChip: {
    borderWidth: StyleSheet.hairlineWidth,
    borderRadius: 8,
    paddingVertical: 6,
    paddingHorizontal: 10,
  },
});
