import { useCallback, useEffect, useState } from 'react'
import { ApiError } from './client'
import {
  callHomeAssistantService,
  fetchHomeAssistantEntities,
  fetchHomeAssistantStatus,
} from './homeAssistant'
import type { HAEntityResponse, HomeAssistantStatusResponse } from './homeAssistant'

export type HomeAssistantStatusState =
  | { kind: 'loading' }
  | { kind: 'success'; data: HomeAssistantStatusResponse }
  | { kind: 'error' }

export type HomeAssistantEntitiesState =
  | { kind: 'loading' }
  | { kind: 'success'; data: HAEntityResponse[] }
  | { kind: 'unavailable' }
  | { kind: 'error' }

// Domains 041_Home_Assistant's widget can toggle on/off — the only two
// Home Assistant domains with a universal, argument-free turn_on/turn_off
// service pair; every other domain (sensor, climate, media_player, ...) is
// shown read-only, deliberately not exposed via this same toggle control.
const TOGGLEABLE_DOMAINS = new Set(['light', 'switch'])

export function isToggleable(entity: HAEntityResponse): boolean {
  return TOGGLEABLE_DOMAINS.has(entity.domain)
}

export interface UseHomeAssistantResult {
  status: HomeAssistantStatusState
  entitiesState: HomeAssistantEntitiesState
  togglingEntityId: string | null
  toggle: (entity: HAEntityResponse) => Promise<void>
  turningOffAllLights: boolean
  turnOffAllLights: () => Promise<void>
}

// Mirrors useFileManager.ts's split status/list state shape: a one-shot
// GET .../status (is Home Assistant even configured) plus a separately
// tracked entity list that this widget's own toggle calls also refresh.
export function useHomeAssistant(): UseHomeAssistantResult {
  const [status, setStatus] = useState<HomeAssistantStatusState>({ kind: 'loading' })
  const [entitiesState, setEntitiesState] = useState<HomeAssistantEntitiesState>({
    kind: 'loading',
  })
  const [togglingEntityId, setTogglingEntityId] = useState<string | null>(null)
  const [turningOffAllLights, setTurningOffAllLights] = useState(false)

  useEffect(() => {
    let cancelled = false

    fetchHomeAssistantStatus()
      .then((data) => {
        if (!cancelled) setStatus({ kind: 'success', data })
      })
      .catch(() => {
        if (!cancelled) setStatus({ kind: 'error' })
      })

    return () => {
      cancelled = true
    }
  }, [])

  const load = useCallback(async () => {
    setEntitiesState({ kind: 'loading' })
    try {
      const data = await fetchHomeAssistantEntities()
      setEntitiesState({ kind: 'success', data: data.entities })
    } catch (err) {
      // The backend returns 503 when Home Assistant isn't configured or
      // fails to respond (see plugins/home-assistant/router.py).
      if (err instanceof ApiError && err.status === 503) {
        setEntitiesState({ kind: 'unavailable' })
      } else {
        setEntitiesState({ kind: 'error' })
      }
    }
  }, [])

  useEffect(() => {
    void load()
  }, [load])

  const toggle = useCallback(
    async (entity: HAEntityResponse) => {
      setTogglingEntityId(entity.entity_id)
      try {
        const service = entity.state === 'on' ? 'turn_off' : 'turn_on'
        await callHomeAssistantService(entity.domain, service, entity.entity_id)
        await load()
      } finally {
        setTogglingEntityId(null)
      }
    },
    [load],
  )

  // 042_Device_Control: a domain-wide call (no entity_id) — Home
  // Assistant's own REST API convention for "every entity registered for
  // this service", not a client-side loop over each light individually.
  // Mirrors the voice intent's own "turn off the lights" handler
  // (plugins/home-assistant/intents.py), same underlying capability.
  const turnOffAllLights = useCallback(async () => {
    setTurningOffAllLights(true)
    try {
      await callHomeAssistantService('light', 'turn_off')
      await load()
    } finally {
      setTurningOffAllLights(false)
    }
  }, [load])

  return {
    status,
    entitiesState,
    togglingEntityId,
    toggle,
    turningOffAllLights,
    turnOffAllLights,
  }
}
