import { NativeStackScreenProps } from '@react-navigation/native-stack';
import React from 'react';
import { Pressable, ScrollView, StyleSheet, Text, View } from 'react-native';
import { ErrorView, LoadingView } from '../components/StateViews';
import { useHealth } from '../hooks/useHealth';
import { RootStackParamList } from '../navigation/types';
import { useAppTheme } from '../theme/useAppTheme';

type Props = NativeStackScreenProps<RootStackParamList, 'Home'>;

const NAV_TILES: { label: string; screen: keyof RootStackParamList }[] = [
  { label: 'Reminders', screen: 'Reminders' },
  { label: 'Alarms', screen: 'Alarms' },
  { label: 'Todos', screen: 'Todos' },
  { label: 'Shopping List', screen: 'ShoppingList' },
  { label: 'Notes', screen: 'Notes' },
  { label: 'Calendar', screen: 'Calendar' },
];

export function HomeScreen({ navigation }: Props) {
  const { colors } = useAppTheme();
  const { state, refetch } = useHealth();

  return (
    <ScrollView
      style={{ backgroundColor: colors.background }}
      contentContainerStyle={styles.container}
    >
      <Text style={[styles.greeting, { color: colors.text }]}>
        {state.status === 'ready' ? `Hello, I'm ${state.data.app_name}` : 'Digital Chintu'}
      </Text>

      {state.status === 'loading' ? <LoadingView /> : null}
      {state.status === 'unreachable' || state.status === 'error' ? (
        <ErrorView message={state.message} onRetry={refetch} testID="health-error-view" />
      ) : null}
      {state.status === 'ready' ? (
        <Text
          style={[styles.status, { color: state.data.status === 'ok' ? colors.success : colors.danger }]}
          testID="health-status"
        >
          Server: {state.data.status} ({state.data.environment})
        </Text>
      ) : null}

      <View style={styles.grid}>
        {NAV_TILES.map(tile => (
          <Pressable
            key={tile.screen}
            onPress={() => navigation.navigate(tile.screen)}
            accessibilityRole="button"
            style={[styles.tile, { backgroundColor: colors.surface, borderColor: colors.border }]}
          >
            <Text style={[styles.tileLabel, { color: colors.text }]}>{tile.label}</Text>
          </Pressable>
        ))}
      </View>
    </ScrollView>
  );
}

const styles = StyleSheet.create({
  container: {
    padding: 20,
    paddingTop: 32,
  },
  greeting: {
    fontSize: 26,
    fontWeight: '700',
    marginBottom: 8,
  },
  status: {
    fontSize: 14,
    marginBottom: 20,
  },
  grid: {
    flexDirection: 'row',
    flexWrap: 'wrap',
    gap: 12,
  },
  tile: {
    width: '47%',
    borderWidth: StyleSheet.hairlineWidth,
    borderRadius: 14,
    paddingVertical: 24,
    alignItems: 'center',
  },
  tileLabel: {
    fontSize: 16,
    fontWeight: '600',
  },
});
