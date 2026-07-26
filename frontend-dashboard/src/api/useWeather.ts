import { useEffect, useState } from 'react'
import { ApiError } from './client'
import { fetchCurrentWeather } from './weather'
import type { WeatherSnapshotResponse } from './weather'

export type WeatherState =
  | { kind: 'loading' }
  | { kind: 'success'; data: WeatherSnapshotResponse }
  | { kind: 'unavailable' }
  | { kind: 'error' }

export interface UseWeatherResult {
  weatherState: WeatherState
}

// No status pre-check, same reasoning as useCalendar.ts: there's no form
// to disable ahead of time here (the widget just shows current
// conditions on load), so the fetch's own 503 ("not configured or the
// provider failed") already tells the widget everything it needs — see
// backend/app/api/v1/endpoints/weather.py's get_current_weather.
export function useWeather(): UseWeatherResult {
  const [weatherState, setWeatherState] = useState<WeatherState>({ kind: 'loading' })

  useEffect(() => {
    let cancelled = false

    fetchCurrentWeather()
      .then((data) => {
        if (!cancelled) setWeatherState({ kind: 'success', data })
      })
      .catch((err: unknown) => {
        if (cancelled) return
        if (err instanceof ApiError && err.status === 503) {
          setWeatherState({ kind: 'unavailable' })
        } else {
          setWeatherState({ kind: 'error' })
        }
      })

    return () => {
      cancelled = true
    }
  }, [])

  return { weatherState }
}
