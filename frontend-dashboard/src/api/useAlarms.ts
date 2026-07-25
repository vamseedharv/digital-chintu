import { useCallback, useEffect, useState } from 'react'
import { createAlarm, deleteAlarm, fetchAlarms, updateAlarm } from './alarms'
import type { AlarmCreate, AlarmResponse, AlarmUpdate } from './alarms'

export type AlarmsState =
  { kind: 'loading' } | { kind: 'success'; data: AlarmResponse[] } | { kind: 'error' }

// Polls so an alarm the scheduler just fired (last_fired_at) shows up
// without a manual reload — same stand-in reasoning as useReminders.ts,
// pending a real push mechanism from 029_Notifications.
const REFRESH_INTERVAL_MS = 5_000

export interface UseAlarmsResult {
  state: AlarmsState
  create: (body: AlarmCreate) => Promise<void>
  update: (id: number, body: AlarmUpdate) => Promise<void>
  remove: (id: number) => Promise<void>
}

export function useAlarms(): UseAlarmsResult {
  const [state, setState] = useState<AlarmsState>({ kind: 'loading' })

  const load = useCallback(async () => {
    try {
      const data = await fetchAlarms()
      setState({ kind: 'success', data: data.alarms })
    } catch {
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
    async (body: AlarmCreate) => {
      await createAlarm(body)
      await load()
    },
    [load],
  )

  const update = useCallback(
    async (id: number, body: AlarmUpdate) => {
      await updateAlarm(id, body)
      await load()
    },
    [load],
  )

  const remove = useCallback(
    async (id: number) => {
      await deleteAlarm(id)
      await load()
    },
    [load],
  )

  return { state, create, update, remove }
}
