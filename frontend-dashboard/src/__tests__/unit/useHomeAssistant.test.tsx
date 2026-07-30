import { act, renderHook, waitFor } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { useHomeAssistant } from '../../api/useHomeAssistant'

function jsonResponse(data: unknown, ok = true, status = ok ? 200 : 500) {
  return { ok, status, json: async () => data }
}

const STATUS_AVAILABLE = { available: true }
const STATUS_UNAVAILABLE = { available: false }

const LIGHT_ENTITY = {
  entity_id: 'light.kitchen',
  domain: 'light',
  friendly_name: 'Kitchen Light',
  state: 'off',
  last_changed: '2026-01-01T00:00:00Z',
}

describe('useHomeAssistant', () => {
  afterEach(() => {
    vi.unstubAllGlobals()
  })

  it('loads status and the entity list on mount', async () => {
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(jsonResponse(STATUS_AVAILABLE))
      .mockResolvedValueOnce(jsonResponse({ entities: [LIGHT_ENTITY] }))
    vi.stubGlobal('fetch', fetchMock)

    const { result } = renderHook(() => useHomeAssistant())

    await waitFor(() => {
      expect(result.current.status).toEqual({ kind: 'success', data: STATUS_AVAILABLE })
    })
    await waitFor(() => {
      expect(result.current.entitiesState).toEqual({ kind: 'success', data: [LIGHT_ENTITY] })
    })
  })

  it('marks the entity list unavailable when the backend returns 503', async () => {
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(jsonResponse(STATUS_UNAVAILABLE))
      .mockResolvedValueOnce(jsonResponse({ detail: 'not configured' }, false, 503))
    vi.stubGlobal('fetch', fetchMock)

    const { result } = renderHook(() => useHomeAssistant())

    await waitFor(() => {
      expect(result.current.entitiesState).toEqual({ kind: 'unavailable' })
    })
  })

  it('marks the entity list as an error on a non-503 failure', async () => {
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(jsonResponse(STATUS_AVAILABLE))
      .mockResolvedValueOnce(jsonResponse({ detail: 'boom' }, false, 500))
    vi.stubGlobal('fetch', fetchMock)

    const { result } = renderHook(() => useHomeAssistant())

    await waitFor(() => {
      expect(result.current.entitiesState).toEqual({ kind: 'error' })
    })
  })

  it('calls the turn_on service and reloads when toggling an off entity', async () => {
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(jsonResponse(STATUS_AVAILABLE))
      .mockResolvedValueOnce(jsonResponse({ entities: [LIGHT_ENTITY] }))
      .mockResolvedValueOnce({ ok: true, status: 204, json: async () => undefined })
      .mockResolvedValueOnce(
        jsonResponse({ entities: [{ ...LIGHT_ENTITY, state: 'on' }] }),
      )
    vi.stubGlobal('fetch', fetchMock)

    const { result } = renderHook(() => useHomeAssistant())
    await waitFor(() => expect(result.current.entitiesState.kind).toBe('success'))

    await act(async () => {
      await result.current.toggle(LIGHT_ENTITY)
    })

    expect(fetchMock).toHaveBeenCalledWith(
      expect.stringContaining('/api/v1/plugins/home-assistant/services/light/turn_on'),
      expect.objectContaining({
        method: 'POST',
        body: JSON.stringify({ entity_id: 'light.kitchen' }),
      }),
    )
    await waitFor(() => {
      expect(
        result.current.entitiesState.kind === 'success' && result.current.entitiesState.data[0]?.state,
      ).toBe('on')
    })
    expect(result.current.togglingEntityId).toBeNull()
  })

  it('calls the turn_off service when toggling an on entity', async () => {
    const onEntity = { ...LIGHT_ENTITY, state: 'on' }
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(jsonResponse(STATUS_AVAILABLE))
      .mockResolvedValueOnce(jsonResponse({ entities: [onEntity] }))
      .mockResolvedValueOnce({ ok: true, status: 204, json: async () => undefined })
      .mockResolvedValueOnce(jsonResponse({ entities: [LIGHT_ENTITY] }))
    vi.stubGlobal('fetch', fetchMock)

    const { result } = renderHook(() => useHomeAssistant())
    await waitFor(() => expect(result.current.entitiesState.kind).toBe('success'))

    await act(async () => {
      await result.current.toggle(onEntity)
    })

    expect(fetchMock).toHaveBeenCalledWith(
      expect.stringContaining('/api/v1/plugins/home-assistant/services/light/turn_off'),
      expect.anything(),
    )
  })

  it('calls the domain-wide turn_off service with no entity_id and reloads', async () => {
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(jsonResponse(STATUS_AVAILABLE))
      .mockResolvedValueOnce(jsonResponse({ entities: [LIGHT_ENTITY] }))
      .mockResolvedValueOnce({ ok: true, status: 204, json: async () => undefined })
      .mockResolvedValueOnce(jsonResponse({ entities: [{ ...LIGHT_ENTITY, state: 'off' }] }))
    vi.stubGlobal('fetch', fetchMock)

    const { result } = renderHook(() => useHomeAssistant())
    await waitFor(() => expect(result.current.entitiesState.kind).toBe('success'))

    await act(async () => {
      await result.current.turnOffAllLights()
    })

    expect(fetchMock).toHaveBeenCalledWith(
      expect.stringContaining('/api/v1/plugins/home-assistant/services/light/turn_off'),
      expect.objectContaining({ method: 'POST', body: JSON.stringify({}) }),
    )
    expect(result.current.turningOffAllLights).toBe(false)
  })
})
