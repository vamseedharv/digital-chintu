import { useCallback, useEffect, useState } from 'react'
import { createReminder, deleteReminder, fetchReminders, updateReminder } from './reminders'
import type { ReminderCreate, ReminderResponse, ReminderUpdate } from './reminders'

export type RemindersState =
  { kind: 'loading' } | { kind: 'success'; data: ReminderResponse[] } | { kind: 'error' }

// Polls for changes so a reminder the scheduler just fired shows up
// without a manual reload — 029_Notifications (unstarted) will
// eventually replace this with a real push mechanism; see
// docs/features/017_Reminders.md's "Notification delivery (stub for
// 029)" for why polling is this pass's honest stand-in.
const REFRESH_INTERVAL_MS = 5_000

export interface UseRemindersResult {
  state: RemindersState
  create: (body: ReminderCreate) => Promise<void>
  update: (id: number, body: ReminderUpdate) => Promise<void>
  remove: (id: number) => Promise<void>
}

export function useReminders(): UseRemindersResult {
  const [state, setState] = useState<RemindersState>({ kind: 'loading' })

  const load = useCallback(async () => {
    try {
      const data = await fetchReminders()
      setState({ kind: 'success', data: data.reminders })
    } catch {
      // A transient poll failure shouldn't blow away an already-loaded,
      // known-good list — only surface the error state before any
      // successful load has happened.
      setState((previous) => (previous.kind === 'success' ? previous : { kind: 'error' }))
    }
  }, [])

  useEffect(() => {
    let cancelled = false

    void load()
    const id = setInterval(() => {
      if (!cancelled) void load()
    }, REFRESH_INTERVAL_MS)

    return () => {
      cancelled = true
      clearInterval(id)
    }
  }, [load])

  const create = useCallback(
    async (body: ReminderCreate) => {
      await createReminder(body)
      await load()
    },
    [load],
  )

  const update = useCallback(
    async (id: number, body: ReminderUpdate) => {
      await updateReminder(id, body)
      await load()
    },
    [load],
  )

  const remove = useCallback(
    async (id: number) => {
      await deleteReminder(id)
      await load()
    },
    [load],
  )

  return { state, create, update, remove }
}
