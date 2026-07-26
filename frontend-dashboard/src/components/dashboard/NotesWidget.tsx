import { useState } from 'react'
import type { FormEvent } from 'react'
import { NotebookPen, Trash2 } from 'lucide-react'
import type { NoteResponse } from '../../api/notes'
import { useNotes } from '../../api/useNotes'
import { useTranslation } from '../../i18n/useTranslation'
import { Button } from '../ui/Button'
import { Text } from '../ui/Text'
import { WidgetCard } from './WidgetCard'

const FIELD_CLASSES =
  'min-w-0 rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 shadow-sm transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand-500 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-50'

const PREVIEW_LENGTH = 80

function bodyPreview(body: string): string {
  const singleLine = body.replace(/\s+/g, ' ').trim()
  return singleLine.length > PREVIEW_LENGTH
    ? `${singleLine.slice(0, PREVIEW_LENGTH)}…`
    : singleLine
}

interface NoteRowProps {
  note: NoteResponse
  onDelete: (id: number) => void
  onSave: (id: number, title: string | null, body: string) => void
}

function NoteRow({ note, onDelete, onSave }: NoteRowProps) {
  const { t } = useTranslation()
  const [editing, setEditing] = useState(false)
  const [draftTitle, setDraftTitle] = useState(note.title ?? '')
  const [draftBody, setDraftBody] = useState(note.body)

  const startEditing = () => {
    setDraftTitle(note.title ?? '')
    setDraftBody(note.body)
    setEditing(true)
  }

  const handleSave = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    const trimmedBody = draftBody.trim()
    if (!trimmedBody) return
    onSave(note.id, draftTitle.trim() || null, trimmedBody)
    setEditing(false)
  }

  if (editing) {
    return (
      <li>
        <form onSubmit={handleSave} className="flex flex-col gap-2">
          <input
            value={draftTitle}
            onChange={(event) => setDraftTitle(event.target.value)}
            placeholder={t('dashboard.notes.titlePlaceholder')}
            aria-label={t('dashboard.notes.editTitleLabel')}
            className={FIELD_CLASSES}
          />
          <textarea
            value={draftBody}
            onChange={(event) => setDraftBody(event.target.value)}
            aria-label={t('dashboard.notes.editBodyLabel')}
            rows={3}
            className={FIELD_CLASSES}
          />
          <div className="flex items-center gap-2">
            <Button type="submit" size="sm">
              {t('common.save')}
            </Button>
            <Button type="button" size="sm" variant="secondary" onClick={() => setEditing(false)}>
              {t('dashboard.notes.cancel')}
            </Button>
          </div>
        </form>
      </li>
    )
  }

  return (
    <li className="flex items-start gap-3">
      <button
        type="button"
        onClick={startEditing}
        aria-label={t('dashboard.notes.edit', { title: note.title ?? bodyPreview(note.body) })}
        className="min-w-0 flex-1 text-left"
      >
        <Text className="truncate font-medium">{note.title ?? bodyPreview(note.body)}</Text>
        {note.title && (
          <Text variant="caption" className="truncate">
            {bodyPreview(note.body)}
          </Text>
        )}
      </button>
      <button
        type="button"
        onClick={() => onDelete(note.id)}
        aria-label={t('dashboard.notes.delete', { title: note.title ?? bodyPreview(note.body) })}
        className="mt-0.5 shrink-0 text-slate-400 hover:text-red-600 dark:hover:text-red-400"
      >
        <Trash2 className="h-4 w-4" aria-hidden="true" />
      </button>
    </li>
  )
}

// 021_Notes' dashboard entry point — a real, functioning widget. The
// search box filters against this same client's own list of notes (a
// query param on GET /api/v1/notes) — a separate, notes-scoped in-app
// search, not a merge into 034_Search's web-only SearchWidget. See
// docs/features/021_Notes.md's "Precondition check" for why the two stay
// independent.
export function NotesWidget() {
  const { t } = useTranslation()
  const { state, query, search, create, update, remove } = useNotes()
  const [title, setTitle] = useState('')
  const [bodyText, setBodyText] = useState('')

  const handleSubmit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    const trimmedBody = bodyText.trim()
    if (!trimmedBody) return
    void create({ title: title.trim() || null, body: trimmedBody })
    setTitle('')
    setBodyText('')
  }

  return (
    <WidgetCard icon={NotebookPen} title={t('dashboard.notes.title')}>
      <form onSubmit={handleSubmit} className="flex flex-col gap-2">
        <input
          value={title}
          onChange={(event) => setTitle(event.target.value)}
          placeholder={t('dashboard.notes.titlePlaceholder')}
          aria-label={t('dashboard.notes.formTitleLabel')}
          className={FIELD_CLASSES}
        />
        <textarea
          value={bodyText}
          onChange={(event) => setBodyText(event.target.value)}
          placeholder={t('dashboard.notes.bodyPlaceholder')}
          aria-label={t('dashboard.notes.formBodyLabel')}
          rows={2}
          className={FIELD_CLASSES}
        />
        <Button type="submit" disabled={!bodyText.trim()} className="self-start">
          {t('dashboard.notes.add')}
        </Button>
      </form>

      <input
        value={query}
        onChange={(event) => search(event.target.value)}
        placeholder={t('dashboard.notes.searchPlaceholder')}
        aria-label={t('dashboard.notes.searchLabel')}
        className={`mt-3 ${FIELD_CLASSES}`}
      />

      <div className="mt-3">
        {/* No role="alert" here — HealthStatus already raises its own
            alert when the backend is broadly unreachable; see
            RemindersWidget's/TodoWidget's identical reasoning. */}
        {state.kind === 'error' && <Text variant="muted">{t('dashboard.notes.loadError')}</Text>}

        {state.kind === 'success' && state.data.length === 0 && (
          <Text variant="muted">
            {query ? t('dashboard.notes.noResults') : t('dashboard.notes.empty')}
          </Text>
        )}

        {state.kind === 'success' && state.data.length > 0 && (
          <ul className="space-y-3">
            {state.data.map((note) => (
              <NoteRow
                key={note.id}
                note={note}
                onDelete={(id) => void remove(id)}
                onSave={(id, newTitle, newBody) =>
                  void update(id, { title: newTitle, body: newBody })
                }
              />
            ))}
          </ul>
        )}
      </div>
    </WidgetCard>
  )
}
