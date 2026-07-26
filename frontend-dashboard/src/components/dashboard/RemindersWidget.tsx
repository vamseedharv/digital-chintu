import { useState } from 'react'
import type { FormEvent } from 'react'
import { Bell, Trash2 } from 'lucide-react'
import type { ReminderResponse } from '../../api/reminders'
import { useReminders } from '../../api/useReminders'
import { INTL_TAG } from '../../i18n/translations'
import { useTranslation } from '../../i18n/useTranslation'
import { Button } from '../ui/Button'
import type { IconBadgeAccent } from '../ui/IconBadge'
import { Text } from '../ui/Text'
import { WidgetCard } from './WidgetCard'

const FIELD_CLASSES =
  'min-w-0 rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 shadow-sm transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand-500 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-50'

// The <input type="datetime-local"> value format (no timezone — it's
// always the *browser's* local time); converted to/from a real UTC ISO
// string at the API boundary so the backend never has to guess what
// timezone a naive value was meant in (see
// backend/app/api/v1/endpoints/reminders.py's own remind_at validation).
function toDatetimeLocalValue(isoString: string): string {
  const date = new Date(isoString)
  const pad = (n: number) => String(n).padStart(2, '0')
  return (
    `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}` +
    `T${pad(date.getHours())}:${pad(date.getMinutes())}`
  )
}

function fromDatetimeLocalValue(value: string): string {
  return new Date(value).toISOString()
}

function defaultRemindAtValue(): string {
  const inOneHour = new Date(Date.now() + 60 * 60 * 1000)
  return toDatetimeLocalValue(inOneHour.toISOString())
}

interface ReminderRowProps {
  reminder: ReminderResponse
  onToggleComplete: (id: number, completed: boolean) => void
  onDelete: (id: number) => void
  onSave: (id: number, title: string, remindAt: string) => void
}

function ReminderRow({ reminder, onToggleComplete, onDelete, onSave }: ReminderRowProps) {
  const { t, locale } = useTranslation()
  const [editing, setEditing] = useState(false)
  const [draftTitle, setDraftTitle] = useState(reminder.title)
  const [draftRemindAt, setDraftRemindAt] = useState(() => toDatetimeLocalValue(reminder.remind_at))

  const startEditing = () => {
    setDraftTitle(reminder.title)
    setDraftRemindAt(toDatetimeLocalValue(reminder.remind_at))
    setEditing(true)
  }

  const handleSave = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    const trimmed = draftTitle.trim()
    if (!trimmed) return
    onSave(reminder.id, trimmed, fromDatetimeLocalValue(draftRemindAt))
    setEditing(false)
  }

  if (editing) {
    return (
      <li>
        <form onSubmit={handleSave} className="flex flex-wrap items-center gap-2">
          <input
            value={draftTitle}
            onChange={(event) => setDraftTitle(event.target.value)}
            aria-label={t('dashboard.reminders.editTitleLabel')}
            className={`flex-1 ${FIELD_CLASSES}`}
          />
          <input
            type="datetime-local"
            value={draftRemindAt}
            onChange={(event) => setDraftRemindAt(event.target.value)}
            aria-label={t('dashboard.reminders.editRemindAtLabel')}
            className={FIELD_CLASSES}
          />
          <Button type="submit" size="sm">
            {t('common.save')}
          </Button>
          <Button type="button" size="sm" variant="secondary" onClick={() => setEditing(false)}>
            {t('dashboard.reminders.cancel')}
          </Button>
        </form>
      </li>
    )
  }

  const intlTag = INTL_TAG[locale]

  return (
    <li className="flex items-center gap-3">
      <input
        type="checkbox"
        checked={reminder.completed}
        onChange={(event) => onToggleComplete(reminder.id, event.target.checked)}
        aria-label={t('dashboard.reminders.markComplete', { title: reminder.title })}
        className="h-4 w-4 shrink-0 rounded border-slate-300 text-brand-600 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand-500 dark:border-slate-700"
      />
      <button
        type="button"
        onClick={startEditing}
        aria-label={t('dashboard.reminders.edit', { title: reminder.title })}
        className="min-w-0 flex-1 text-left"
      >
        <Text className={reminder.completed ? 'truncate line-through' : 'truncate'}>
          {reminder.title}
        </Text>
        <Text variant="caption">
          {new Date(reminder.remind_at).toLocaleString(intlTag, {
            dateStyle: 'medium',
            timeStyle: 'short',
          })}
        </Text>
      </button>
      {reminder.fired_at && (
        <Text
          variant="caption"
          className="shrink-0 font-medium uppercase tracking-wide text-brand-600 dark:text-brand-400"
        >
          {t('dashboard.reminders.notified')}
        </Text>
      )}
      <button
        type="button"
        onClick={() => onDelete(reminder.id)}
        aria-label={t('dashboard.reminders.delete', { title: reminder.title })}
        className="shrink-0 text-slate-400 hover:text-red-600 dark:hover:text-red-400"
      >
        <Trash2 className="h-4 w-4" aria-hidden="true" />
      </button>
    </li>
  )
}

// 017_Reminders' dashboard entry point — a real, functioning widget (not
// a PlaceholderWidget) since reminders are actually implemented in this
// pass, unlike To-do/Shopping list still above it on the grid.
export function RemindersWidget({ accent }: { accent?: IconBadgeAccent }) {
  const { t } = useTranslation()
  const { state, create, update, remove } = useReminders()
  const [title, setTitle] = useState('')
  const [remindAt, setRemindAt] = useState(defaultRemindAtValue)

  const handleSubmit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    const trimmed = title.trim()
    if (!trimmed || !remindAt) return
    void create({ title: trimmed, remind_at: fromDatetimeLocalValue(remindAt) })
    setTitle('')
    setRemindAt(defaultRemindAtValue())
  }

  return (
    <WidgetCard icon={Bell} title={t('dashboard.reminders.title')} accent={accent}>
      <form onSubmit={handleSubmit} className="flex flex-wrap gap-2">
        <input
          value={title}
          onChange={(event) => setTitle(event.target.value)}
          placeholder={t('dashboard.reminders.titlePlaceholder')}
          aria-label={t('dashboard.reminders.formTitleLabel')}
          className={`flex-1 ${FIELD_CLASSES}`}
        />
        <input
          type="datetime-local"
          value={remindAt}
          onChange={(event) => setRemindAt(event.target.value)}
          aria-label={t('dashboard.reminders.remindAtLabel')}
          className={FIELD_CLASSES}
        />
        <Button type="submit" disabled={!title.trim()}>
          {t('dashboard.reminders.add')}
        </Button>
      </form>

      <div className="mt-3">
        {/* No role="alert" here — when the backend is broadly unreachable,
            HealthStatus already raises its own alert for that; a second
            alert per widget would just double-announce the same root
            cause (see SearchWidget's identical reasoning, 034_Search). */}
        {state.kind === 'error' && (
          <Text variant="muted">{t('dashboard.reminders.loadError')}</Text>
        )}

        {state.kind === 'success' && state.data.length === 0 && (
          <Text variant="muted">{t('dashboard.reminders.empty')}</Text>
        )}

        {state.kind === 'success' && state.data.length > 0 && (
          <ul className="space-y-3">
            {state.data.map((reminder) => (
              <ReminderRow
                key={reminder.id}
                reminder={reminder}
                onToggleComplete={(id, completed) => void update(id, { completed })}
                onDelete={(id) => void remove(id)}
                onSave={(id, newTitle, newRemindAt) =>
                  void update(id, { title: newTitle, remind_at: newRemindAt })
                }
              />
            ))}
          </ul>
        )}
      </div>
    </WidgetCard>
  )
}
