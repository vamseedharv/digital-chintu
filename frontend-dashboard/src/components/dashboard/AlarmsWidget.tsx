import { useState } from 'react'
import type { FormEvent } from 'react'
import { AlarmClock, Trash2 } from 'lucide-react'
import type { AlarmResponse, Weekday } from '../../api/alarms'
import { ALL_WEEKDAYS } from '../../api/alarms'
import { useAlarms } from '../../api/useAlarms'
import type { TranslationKey } from '../../i18n/translations'
import { useTranslation } from '../../i18n/useTranslation'
import { Button } from '../ui/Button'
import type { IconBadgeAccent } from '../ui/IconBadge'
import { Text } from '../ui/Text'
import { WidgetCard } from './WidgetCard'

const FIELD_CLASSES =
  'min-w-0 rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 shadow-sm transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand-500 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-50'

const DAY_SHORT_KEY: Record<Weekday, TranslationKey> = {
  monday: 'dashboard.alarms.day.monday.short',
  tuesday: 'dashboard.alarms.day.tuesday.short',
  wednesday: 'dashboard.alarms.day.wednesday.short',
  thursday: 'dashboard.alarms.day.thursday.short',
  friday: 'dashboard.alarms.day.friday.short',
  saturday: 'dashboard.alarms.day.saturday.short',
  sunday: 'dashboard.alarms.day.sunday.short',
}

const DAY_FULL_KEY: Record<Weekday, TranslationKey> = {
  monday: 'dashboard.alarms.day.monday.full',
  tuesday: 'dashboard.alarms.day.tuesday.full',
  wednesday: 'dashboard.alarms.day.wednesday.full',
  thursday: 'dashboard.alarms.day.thursday.full',
  friday: 'dashboard.alarms.day.friday.full',
  saturday: 'dashboard.alarms.day.saturday.full',
  sunday: 'dashboard.alarms.day.sunday.full',
}

function toggleDay(days: Weekday[], day: Weekday): Weekday[] {
  return days.includes(day) ? days.filter((d) => d !== day) : [...days, day]
}

interface DayTogglesProps {
  selected: Weekday[]
  onToggle: (day: Weekday) => void
}

function DayToggles({ selected, onToggle }: DayTogglesProps) {
  const { t } = useTranslation()

  return (
    <div className="flex flex-wrap gap-1" role="group" aria-label={t('dashboard.alarms.timeLabel')}>
      {ALL_WEEKDAYS.map((day) => {
        const isSelected = selected.includes(day)
        return (
          <button
            key={day}
            type="button"
            onClick={() => onToggle(day)}
            aria-pressed={isSelected}
            aria-label={t(DAY_FULL_KEY[day])}
            className={
              isSelected
                ? 'rounded-md bg-brand-600 px-2 py-1 text-xs font-medium text-white'
                : 'rounded-md border border-slate-300 px-2 py-1 text-xs font-medium text-slate-600 dark:border-slate-700 dark:text-slate-300'
            }
          >
            {t(DAY_SHORT_KEY[day])}
          </button>
        )
      })}
    </div>
  )
}

interface AlarmRowProps {
  alarm: AlarmResponse
  onToggleEnabled: (id: number, enabled: boolean) => void
  onDelete: (id: number) => void
  onSave: (id: number, label: string, timeOfDay: string, daysOfWeek: Weekday[]) => void
}

function AlarmRow({ alarm, onToggleEnabled, onDelete, onSave }: AlarmRowProps) {
  const { t } = useTranslation()
  const [editing, setEditing] = useState(false)
  const [draftLabel, setDraftLabel] = useState(alarm.label)
  const [draftTime, setDraftTime] = useState(alarm.time_of_day.slice(0, 5))
  const [draftDays, setDraftDays] = useState<Weekday[]>(alarm.days_of_week)

  const startEditing = () => {
    setDraftLabel(alarm.label)
    setDraftTime(alarm.time_of_day.slice(0, 5))
    setDraftDays(alarm.days_of_week)
    setEditing(true)
  }

  const handleSave = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    const trimmed = draftLabel.trim()
    if (!trimmed || !draftTime || draftDays.length === 0) return
    onSave(alarm.id, trimmed, draftTime, draftDays)
    setEditing(false)
  }

  if (editing) {
    return (
      <li className="space-y-2">
        <form onSubmit={handleSave} className="flex flex-wrap items-center gap-2">
          <input
            value={draftLabel}
            onChange={(event) => setDraftLabel(event.target.value)}
            aria-label={t('dashboard.alarms.editLabelLabel')}
            className={`flex-1 ${FIELD_CLASSES}`}
          />
          <input
            type="time"
            value={draftTime}
            onChange={(event) => setDraftTime(event.target.value)}
            aria-label={t('dashboard.alarms.editTimeLabel')}
            className={FIELD_CLASSES}
          />
          <Button type="submit" size="sm" disabled={draftDays.length === 0}>
            {t('common.save')}
          </Button>
          <Button type="button" size="sm" variant="secondary" onClick={() => setEditing(false)}>
            {t('dashboard.alarms.cancel')}
          </Button>
        </form>
        <DayToggles
          selected={draftDays}
          onToggle={(day) => setDraftDays(toggleDay(draftDays, day))}
        />
      </li>
    )
  }

  return (
    <li className="flex items-center gap-3">
      <input
        type="checkbox"
        checked={alarm.enabled}
        onChange={(event) => onToggleEnabled(alarm.id, event.target.checked)}
        aria-label={t('dashboard.alarms.toggleEnabled', { label: alarm.label })}
        className="h-4 w-4 shrink-0 rounded border-slate-300 text-brand-600 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand-500 dark:border-slate-700"
      />
      <button
        type="button"
        onClick={startEditing}
        aria-label={t('dashboard.alarms.edit', { label: alarm.label })}
        className="min-w-0 flex-1 text-left"
      >
        <Text
          className={alarm.enabled ? 'truncate' : 'truncate text-slate-400 dark:text-slate-500'}
        >
          {alarm.label} — {alarm.time_of_day.slice(0, 5)}
        </Text>
        <Text variant="caption">
          {alarm.days_of_week.map((day) => t(DAY_SHORT_KEY[day])).join(', ')}
        </Text>
      </button>
      <button
        type="button"
        onClick={() => onDelete(alarm.id)}
        aria-label={t('dashboard.alarms.delete', { label: alarm.label })}
        className="shrink-0 text-slate-400 hover:text-red-600 dark:hover:text-red-400"
      >
        <Trash2 className="h-4 w-4" aria-hidden="true" />
      </button>
    </li>
  )
}

// 018_Alarms' dashboard entry point — a real, functioning widget (not a
// PlaceholderWidget), added fresh to the grid (no prior placeholder tile
// existed for alarms, unlike Reminders/To-do/Shopping).
export function AlarmsWidget({ accent }: { accent?: IconBadgeAccent }) {
  const { t } = useTranslation()
  const { state, create, update, remove } = useAlarms()
  const [label, setLabel] = useState('')
  const [timeOfDay, setTimeOfDay] = useState('07:00')
  const [days, setDays] = useState<Weekday[]>([])

  const handleSubmit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    const trimmed = label.trim()
    if (!trimmed || !timeOfDay || days.length === 0) return
    void create({ label: trimmed, time_of_day: timeOfDay, days_of_week: days })
    setLabel('')
    setDays([])
  }

  return (
    <WidgetCard icon={AlarmClock} title={t('dashboard.alarms.title')} accent={accent}>
      <form onSubmit={handleSubmit} className="space-y-2">
        <div className="flex flex-wrap gap-2">
          <input
            value={label}
            onChange={(event) => setLabel(event.target.value)}
            placeholder={t('dashboard.alarms.labelPlaceholder')}
            aria-label={t('dashboard.alarms.formLabelLabel')}
            className={`flex-1 ${FIELD_CLASSES}`}
          />
          <input
            type="time"
            value={timeOfDay}
            onChange={(event) => setTimeOfDay(event.target.value)}
            aria-label={t('dashboard.alarms.timeLabel')}
            className={FIELD_CLASSES}
          />
          <Button type="submit" disabled={!label.trim() || days.length === 0}>
            {t('dashboard.alarms.add')}
          </Button>
        </div>
        <DayToggles selected={days} onToggle={(day) => setDays(toggleDay(days, day))} />
        {days.length === 0 && (
          <Text variant="caption">{t('dashboard.alarms.selectAtLeastOneDay')}</Text>
        )}
      </form>

      <div className="mt-3">
        {/* No role="alert" here — same reasoning as RemindersWidget/
            SearchWidget: HealthStatus already raises its own alert when
            the backend is broadly unreachable. */}
        {state.kind === 'error' && <Text variant="muted">{t('dashboard.alarms.loadError')}</Text>}

        {state.kind === 'success' && state.data.length === 0 && (
          <Text variant="muted">{t('dashboard.alarms.empty')}</Text>
        )}

        {state.kind === 'success' && state.data.length > 0 && (
          <ul className="space-y-3">
            {state.data.map((alarm) => (
              <AlarmRow
                key={alarm.id}
                alarm={alarm}
                onToggleEnabled={(id, enabled) => void update(id, { enabled })}
                onDelete={(id) => void remove(id)}
                onSave={(id, newLabel, newTime, newDays) =>
                  void update(id, { label: newLabel, time_of_day: newTime, days_of_week: newDays })
                }
              />
            ))}
          </ul>
        )}
      </div>
    </WidgetCard>
  )
}
