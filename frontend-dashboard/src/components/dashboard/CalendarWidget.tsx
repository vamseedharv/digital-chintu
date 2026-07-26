import { useState } from 'react'
import { Bell, CalendarDays } from 'lucide-react'
import type { CalendarEventResponse } from '../../api/calendar'
import { useCalendar } from '../../api/useCalendar'
import { createReminder } from '../../api/reminders'
import { INTL_TAG } from '../../i18n/translations'
import { useTranslation } from '../../i18n/useTranslation'
import { Button } from '../ui/Button'
import { Text } from '../ui/Text'
import { WidgetCard } from './WidgetCard'

type RemindState = 'idle' | 'saving' | 'done' | 'error'

interface CalendarEventRowProps {
  event: CalendarEventResponse
}

// "Remind me" reuses 017_Reminders' existing createReminder() directly —
// no backend changes needed for this integration (see
// docs/features/022_Google_Calendar.md's "Reminders integration"): a
// reminder fires at the event's own start time, same as any other
// reminder.
function CalendarEventRow({ event }: CalendarEventRowProps) {
  const { t, locale } = useTranslation()
  const [remindState, setRemindState] = useState<RemindState>('idle')
  const intlTag = INTL_TAG[locale]

  const handleRemindMe = async () => {
    setRemindState('saving')
    try {
      await createReminder({ title: event.title, remind_at: event.start })
      setRemindState('done')
    } catch {
      setRemindState('error')
    }
  }

  return (
    <li className="flex items-center gap-3">
      <div className="min-w-0 flex-1">
        <Text className="truncate">{event.title}</Text>
        <Text variant="caption">
          {event.all_day
            ? new Date(event.start).toLocaleDateString(intlTag, { dateStyle: 'medium' })
            : new Date(event.start).toLocaleString(intlTag, {
                dateStyle: 'medium',
                timeStyle: 'short',
              })}
          {event.location ? ` · ${event.location}` : ''}
        </Text>
      </div>
      {remindState === 'done' ? (
        <Text
          variant="caption"
          className="shrink-0 font-medium uppercase tracking-wide text-brand-600 dark:text-brand-400"
        >
          {t('dashboard.calendar.reminderSet')}
        </Text>
      ) : (
        <Button
          type="button"
          size="sm"
          variant="secondary"
          onClick={() => void handleRemindMe()}
          loading={remindState === 'saving'}
          aria-label={t('dashboard.calendar.remindMe', { title: event.title })}
        >
          <Bell className="h-4 w-4" aria-hidden="true" />
        </Button>
      )}
      {remindState === 'error' && (
        <Text variant="caption" role="alert" className="shrink-0 text-red-600 dark:text-red-400">
          {t('dashboard.calendar.remindError')}
        </Text>
      )}
    </li>
  )
}

// 022_Google_Calendar's dashboard entry point — a real, functioning
// widget (not a PlaceholderWidget). Read-only by design (see the
// feature's own "Precondition check": a read-only ICS feed avoids the
// OAuth token storage this codebase hasn't built a secrets story for
// yet), so there's no create/edit form here, just the upcoming list.
export function CalendarWidget() {
  const { t } = useTranslation()
  const { eventsState } = useCalendar()

  return (
    <WidgetCard icon={CalendarDays} title={t('dashboard.calendar.title')}>
      {/* No loading indicator for the initial fetch (unlike SearchWidget's,
          which is scoped to an on-demand submit) — matches
          RemindersWidget/TodoWidget/NotesWidget, whose brief initial
          "loading" state renders nothing rather than a second role="status"
          region that would collide with HealthStatus's own while both
          mount-time fetches are in flight together. */}

      {/* No role="alert" here — HealthStatus already raises its own alert
          when the backend is broadly unreachable; see RemindersWidget's
          identical reasoning. */}
      {eventsState.kind === 'unavailable' && (
        <Text variant="muted">{t('dashboard.calendar.unavailable')}</Text>
      )}

      {eventsState.kind === 'error' && (
        <Text variant="muted">{t('dashboard.calendar.loadError')}</Text>
      )}

      {eventsState.kind === 'success' && eventsState.data.length === 0 && (
        <Text variant="muted">{t('dashboard.calendar.empty')}</Text>
      )}

      {eventsState.kind === 'success' && eventsState.data.length > 0 && (
        <ul className="space-y-3">
          {eventsState.data.map((event) => (
            <CalendarEventRow key={event.uid} event={event} />
          ))}
        </ul>
      )}
    </WidgetCard>
  )
}
