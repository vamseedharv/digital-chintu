import React from 'react';
import { ActivityIndicator, Pressable, StyleSheet, Text, View } from 'react-native';
import { useAppTheme } from '../theme/useAppTheme';

export function LoadingView() {
  const { colors } = useAppTheme();
  return (
    <View style={styles.center} testID="loading-view">
      <ActivityIndicator color={colors.accent} />
    </View>
  );
}

interface MessageViewProps {
  message: string;
  onRetry?: () => void;
  testID?: string;
}

/** Used for both "server unreachable" and real error states — the
 * distinction lives in the message text (see useApiResource), not a
 * different component. */
export function ErrorView({ message, onRetry, testID = 'error-view' }: MessageViewProps) {
  const { colors } = useAppTheme();
  return (
    <View style={styles.center} testID={testID}>
      <Text style={[styles.message, { color: colors.danger }]}>{message}</Text>
      {onRetry ? (
        <Pressable onPress={onRetry} accessibilityRole="button" style={styles.retryButton}>
          <Text style={{ color: colors.accent }}>Retry</Text>
        </Pressable>
      ) : null}
    </View>
  );
}

export function EmptyView({ message }: { message: string }) {
  const { colors } = useAppTheme();
  return (
    <View style={styles.center} testID="empty-view">
      <Text style={[styles.message, { color: colors.textMuted }]}>{message}</Text>
    </View>
  );
}

const styles = StyleSheet.create({
  center: {
    flex: 1,
    alignItems: 'center',
    justifyContent: 'center',
    paddingVertical: 32,
  },
  message: {
    fontSize: 15,
    textAlign: 'center',
  },
  retryButton: {
    marginTop: 12,
    paddingVertical: 8,
    paddingHorizontal: 16,
  },
});
