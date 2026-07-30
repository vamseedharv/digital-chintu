import React from 'react';
import { Pressable, StyleSheet, Switch, Text, View } from 'react-native';
import { useAppTheme } from '../theme/useAppTheme';

interface ListRowProps {
  title: string;
  subtitle?: string;
  badge?: string;
  /** Present for check-off-style resources (reminders/todos/shopping). */
  checked?: boolean;
  onToggleChecked?: (next: boolean) => void;
  /** Present for enable-toggle-style resources (alarms). */
  enabled?: boolean;
  onToggleEnabled?: (next: boolean) => void;
  onDelete: () => void;
  testID?: string;
}

export function ListRow({
  title,
  subtitle,
  badge,
  checked,
  onToggleChecked,
  enabled,
  onToggleEnabled,
  onDelete,
  testID,
}: ListRowProps) {
  const { colors } = useAppTheme();

  return (
    <View style={[styles.row, { backgroundColor: colors.surface, borderColor: colors.border }]} testID={testID}>
      {onToggleChecked ? (
        <Pressable
          onPress={() => onToggleChecked(!checked)}
          accessibilityRole="checkbox"
          accessibilityState={{ checked: !!checked }}
          accessibilityLabel={`Mark ${title} as ${checked ? 'not completed' : 'completed'}`}
          style={[styles.checkbox, { borderColor: colors.accent }]}
        >
          {checked ? <View style={[styles.checkboxFill, { backgroundColor: colors.accent }]} /> : null}
        </Pressable>
      ) : null}

      <View style={styles.textColumn}>
        <Text
          style={[
            styles.title,
            { color: colors.text },
            checked ? styles.titleChecked : null,
          ]}
        >
          {title}
        </Text>
        {subtitle ? <Text style={[styles.subtitle, { color: colors.textMuted }]}>{subtitle}</Text> : null}
        {badge ? <Text style={[styles.badge, { color: colors.danger }]}>{badge}</Text> : null}
      </View>

      {onToggleEnabled ? (
        <Switch
          value={!!enabled}
          onValueChange={onToggleEnabled}
          accessibilityLabel={`${title} enabled`}
        />
      ) : null}

      <Pressable
        onPress={onDelete}
        accessibilityRole="button"
        accessibilityLabel={`Delete ${title}`}
        style={styles.deleteButton}
      >
        <Text style={{ color: colors.danger }}>Delete</Text>
      </Pressable>
    </View>
  );
}

const styles = StyleSheet.create({
  row: {
    flexDirection: 'row',
    alignItems: 'center',
    borderWidth: StyleSheet.hairlineWidth,
    borderRadius: 12,
    paddingVertical: 12,
    paddingHorizontal: 14,
    marginBottom: 10,
    gap: 10,
  },
  checkbox: {
    width: 22,
    height: 22,
    borderRadius: 11,
    borderWidth: 2,
    alignItems: 'center',
    justifyContent: 'center',
  },
  checkboxFill: {
    width: 12,
    height: 12,
    borderRadius: 6,
  },
  textColumn: {
    flex: 1,
  },
  title: {
    fontSize: 16,
    fontWeight: '600',
  },
  titleChecked: {
    textDecorationLine: 'line-through',
    opacity: 0.6,
  },
  subtitle: {
    fontSize: 13,
    marginTop: 2,
  },
  badge: {
    fontSize: 12,
    fontWeight: '700',
    marginTop: 2,
  },
  deleteButton: {
    paddingVertical: 6,
    paddingHorizontal: 8,
  },
});
