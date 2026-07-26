import { useState } from 'react'
import type { FormEvent } from 'react'
import { CheckSquare, Trash2 } from 'lucide-react'
import type { TodoResponse } from '../../api/todos'
import { useTodos } from '../../api/useTodos'
import { INTL_TAG } from '../../i18n/translations'
import { useTranslation } from '../../i18n/useTranslation'
import { Button } from '../ui/Button'
import { Text } from '../ui/Text'
import { WidgetCard } from './WidgetCard'

const FIELD_CLASSES =
  'min-w-0 rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 shadow-sm transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand-500 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-50'

// Same <input type="datetime-local"> <-> UTC ISO conversion
// RemindersWidget.tsx uses — the input is always the *browser's* local
// time, converted at the API boundary so the backend never has to guess a
// timezone. Empty string means "no due date", a real, distinct value from
// any date (see docs/features/019_Todo.md).
function toDatetimeLocalValue(isoString: string): string {
  const date = new Date(isoString)
  const pad = (n: number) => String(n).padStart(2, '0')
  return (
    `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}` +
    `T${pad(date.getHours())}:${pad(date.getMinutes())}`
  )
}

function fromDatetimeLocalValue(value: string): string | null {
  return value ? new Date(value).toISOString() : null
}

function isOverdue(todo: TodoResponse): boolean {
  return !todo.completed && todo.due_at !== null && new Date(todo.due_at).getTime() < Date.now()
}

interface TodoRowProps {
  todo: TodoResponse
  onToggleComplete: (id: number, completed: boolean) => void
  onDelete: (id: number) => void
  onSave: (id: number, title: string, dueAt: string | null) => void
}

function TodoRow({ todo, onToggleComplete, onDelete, onSave }: TodoRowProps) {
  const { t, locale } = useTranslation()
  const [editing, setEditing] = useState(false)
  const [draftTitle, setDraftTitle] = useState(todo.title)
  const [draftDueAt, setDraftDueAt] = useState(() => (todo.due_at ? toDatetimeLocalValue(todo.due_at) : ''))

  const startEditing = () => {
    setDraftTitle(todo.title)
    setDraftDueAt(todo.due_at ? toDatetimeLocalValue(todo.due_at) : '')
    setEditing(true)
  }

  const handleSave = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    const trimmed = draftTitle.trim()
    if (!trimmed) return
    onSave(todo.id, trimmed, fromDatetimeLocalValue(draftDueAt))
    setEditing(false)
  }

  if (editing) {
    return (
      <li>
        <form onSubmit={handleSave} className="flex flex-wrap items-center gap-2">
          <input
            value={draftTitle}
            onChange={(event) => setDraftTitle(event.target.value)}
            aria-label={t('dashboard.todo.editTitleLabel')}
            className={`flex-1 ${FIELD_CLASSES}`}
          />
          <input
            type="datetime-local"
            value={draftDueAt}
            onChange={(event) => setDraftDueAt(event.target.value)}
            aria-label={t('dashboard.todo.editDueAtLabel')}
            className={FIELD_CLASSES}
          />
          <Button type="submit" size="sm">
            {t('common.save')}
          </Button>
          <Button type="button" size="sm" variant="secondary" onClick={() => setEditing(false)}>
            {t('dashboard.todo.cancel')}
          </Button>
        </form>
      </li>
    )
  }

  const intlTag = INTL_TAG[locale]
  const overdue = isOverdue(todo)

  return (
    <li className="flex items-center gap-3">
      <input
        type="checkbox"
        checked={todo.completed}
        onChange={(event) => onToggleComplete(todo.id, event.target.checked)}
        aria-label={t('dashboard.todo.markComplete', { title: todo.title })}
        className="h-4 w-4 shrink-0 rounded border-slate-300 text-brand-600 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand-500 dark:border-slate-700"
      />
      <button
        type="button"
        onClick={startEditing}
        aria-label={t('dashboard.todo.edit', { title: todo.title })}
        className="min-w-0 flex-1 text-left"
      >
        <Text className={todo.completed ? 'truncate line-through' : 'truncate'}>{todo.title}</Text>
        {todo.due_at && (
          <Text variant="caption" className={overdue ? 'font-medium text-red-600 dark:text-red-400' : ''}>
            {new Date(todo.due_at).toLocaleString(intlTag, { dateStyle: 'medium', timeStyle: 'short' })}
          </Text>
        )}
      </button>
      {overdue && (
        <Text
          variant="caption"
          className="shrink-0 font-medium uppercase tracking-wide text-red-600 dark:text-red-400"
        >
          {t('dashboard.todo.overdue')}
        </Text>
      )}
      <button
        type="button"
        onClick={() => onDelete(todo.id)}
        aria-label={t('dashboard.todo.delete', { title: todo.title })}
        className="shrink-0 text-slate-400 hover:text-red-600 dark:hover:text-red-400"
      >
        <Trash2 className="h-4 w-4" aria-hidden="true" />
      </button>
    </li>
  )
}

// 019_Todo's dashboard entry point — a real, functioning widget replacing
// the PlaceholderWidget that stood in for it.
export function TodoWidget() {
  const { t } = useTranslation()
  const { state, create, update, remove } = useTodos()
  const [title, setTitle] = useState('')
  const [dueAt, setDueAt] = useState('')

  const handleSubmit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    const trimmed = title.trim()
    if (!trimmed) return
    void create({ title: trimmed, due_at: fromDatetimeLocalValue(dueAt) })
    setTitle('')
    setDueAt('')
  }

  return (
    <WidgetCard icon={CheckSquare} title={t('dashboard.todo.title')}>
      <form onSubmit={handleSubmit} className="flex flex-wrap gap-2">
        <input
          value={title}
          onChange={(event) => setTitle(event.target.value)}
          placeholder={t('dashboard.todo.titlePlaceholder')}
          aria-label={t('dashboard.todo.formTitleLabel')}
          className={`flex-1 ${FIELD_CLASSES}`}
        />
        <input
          type="datetime-local"
          value={dueAt}
          onChange={(event) => setDueAt(event.target.value)}
          aria-label={t('dashboard.todo.dueAtLabel')}
          className={FIELD_CLASSES}
        />
        <Button type="submit" disabled={!title.trim()}>
          {t('dashboard.todo.add')}
        </Button>
      </form>

      <div className="mt-3">
        {/* No role="alert" here — HealthStatus already raises its own alert
            when the backend is broadly unreachable; see RemindersWidget's
            identical reasoning. */}
        {state.kind === 'error' && <Text variant="muted">{t('dashboard.todo.loadError')}</Text>}

        {state.kind === 'success' && state.data.length === 0 && (
          <Text variant="muted">{t('dashboard.todo.empty')}</Text>
        )}

        {state.kind === 'success' && state.data.length > 0 && (
          <ul className="space-y-3">
            {state.data.map((todo) => (
              <TodoRow
                key={todo.id}
                todo={todo}
                onToggleComplete={(id, completed) => void update(id, { completed })}
                onDelete={(id) => void remove(id)}
                onSave={(id, newTitle, newDueAt) =>
                  void update(id, { title: newTitle, due_at: newDueAt })
                }
              />
            ))}
          </ul>
        )}
      </div>
    </WidgetCard>
  )
}
